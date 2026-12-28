#!/usr/bin/env python3
"""@brief Share the JSON messages received from CT6 units with other programs.

   The app that collects data from the CT6 units (ct6_db_store or ct6_app) runs a
   JSONStreamServer. It sends each message it receives to every connected TCP client,
   one JSON object per line. Clients only listen: nothing they send is read, and the CT6
   units aren't contacted (each AYT message sent to a unit restarts its averaging, so a
   second program polling the units would take readings away from the collector).

   Used by
   - ct6_db_store --json / ct6_app --json, which print the messages to stdout.
   - ct6_dash2, which shows the latest message from each unit on its Live tab."""

import json
import os
import queue
import socket
import sys
import threading

from time import time, sleep

DEFAULT_ADDRESS = "127.0.0.1"       # Only this machine can connect by default
DEFAULT_PORT = 29341
MAX_LINE_BYTES = 1024 * 1024        # Longer lines are not from a CT6 collector


class JSONStreamServer(object):
    """@brief Sends each device message to all connected clients.
              Add it to a collector with addDevListener(). hear() never blocks: each client has
              its own queue and thread, and a slow client loses its oldest messages."""

    MAX_CLIENTS = 20
    CLIENT_QUEUE_SIZE = 50
    SEND_TIMEOUT_SECS = 10
    RETRY_SECS = 10

    def __init__(self, uio, address, port):
        """@param uio A UIO instance.
           @param address The local address to listen on ("" or 0.0.0.0 = all interfaces).
           @param port The TCP port to listen on. 0 = disabled."""
        self._uio = uio
        self._address = address or ""
        self._port = int(port or 0)
        self._lock = threading.Lock()
        self._clients = {}              # socket -> queue.Queue of lines (None = close)
        self._server_sock = None
        self._running = False

    def start(self):
        """@brief Start listening in a background thread."""
        if self._port <= 0:
            self._uio.info("JSON server disabled (JSON_SERVER_PORT = 0).")
            return
        self._running = True
        threading.Thread(target=self._serve, daemon=True, name="json_stream_server").start()

    def stop(self):
        """@brief Stop listening and disconnect all clients."""
        self._running = False
        with self._lock:
            server_sock, self._server_sock = self._server_sock, None
            for client_queue in self._clients.values():
                self._put(client_queue, None)
        if server_sock:
            try:
                server_sock.shutdown(socket.SHUT_RDWR)      # Ends the wait in accept()
            except OSError:
                pass
            server_sock.close()

    def client_count(self):
        with self._lock:
            return len(self._clients)

    def hear(self, dev_dict):
        """@brief Called with each message received from a CT6 unit.
           @param dev_dict The device dict."""
        with self._lock:
            if not self._clients:
                return
            line = (json.dumps(dev_dict) + "\n").encode()
            for client_queue in self._clients.values():
                self._put(client_queue, line)

    @staticmethod
    def _put(client_queue, line):
        """@brief Add to a client's queue, dropping its oldest message if full (called with the lock held)."""
        while True:
            try:
                client_queue.put_nowait(line)
                return
            except queue.Full:
                try:
                    client_queue.get_nowait()
                except queue.Empty:
                    pass

    def _open(self):
        """@return The listening socket."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            if os.name != "nt":
                # On Windows this option would let two programs listen on the same port.
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((self._address, self._port))
            sock.listen(5)
            return sock
        except Exception:
            sock.close()
            raise

    def _serve(self):
        """@brief Accept clients. A problem here must never stop data collection, so keep retrying."""
        warned = False
        while self._running:
            try:
                sock = self._open()
            except (OSError, OverflowError) as ex:
                if not warned:
                    self._uio.warn(f"JSON server unable to listen on {self._address}:{self._port} ({ex}). Will keep trying.")
                    warned = True
                sleep(JSONStreamServer.RETRY_SECS)
                continue
            warned = False
            with self._lock:
                self._server_sock = sock
            self._uio.info(f"JSON server listening on {self._address or '0.0.0.0'}:{self._port}")
            try:
                while self._running:
                    client, address = sock.accept()
                    self._add_client(client, address)
            except OSError as ex:
                if self._running:
                    self._uio.warn(f"JSON server error: {ex}")
                    sleep(1)
            finally:
                sock.close()

    def _add_client(self, client, address):
        client.settimeout(JSONStreamServer.SEND_TIMEOUT_SECS)
        client_queue = queue.Queue(maxsize=JSONStreamServer.CLIENT_QUEUE_SIZE)
        with self._lock:
            accepted = len(self._clients) < JSONStreamServer.MAX_CLIENTS
            if accepted:
                self._clients[client] = client_queue
        if not accepted:
            self._uio.warn(f"JSON server: too many clients, {address[0]} refused.")
            client.close()
            return
        self._uio.debug(f"JSON server: {address[0]}:{address[1]} connected.")
        threading.Thread(target=self._send_to_client, args=(client, client_queue), daemon=True,
                         name="json_stream_client").start()

    def _send_to_client(self, client, client_queue):
        try:
            while True:
                line = client_queue.get()
                if line is None:
                    break
                client.sendall(line)
        except OSError:
            pass            # The client has gone
        finally:
            with self._lock:
                self._clients.pop(client, None)
            client.close()


class JSONStreamClient(object):
    """@brief Reads messages from a JSONStreamServer."""

    CONNECT_TIMEOUT_SECS = 5

    def __init__(self, address, port):
        """@param address The address of the machine running the collector.
           @param port The JSON server's TCP port."""
        self.address = "127.0.0.1" if address in (None, "", "0.0.0.0") else address
        self.port = int(port)
        self._sock = None

    def connect(self):
        """@raise OSError if unable to connect."""
        self.close()
        sock = socket.create_connection((self.address, self.port), timeout=JSONStreamClient.CONNECT_TIMEOUT_SECS)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
        sock.settimeout(None)
        self._sock = sock

    def lines(self):
        """@brief Yield each message (a str holding one JSON object) until the server disconnects."""
        with self._sock.makefile("rb") as stream:
            while True:
                line = stream.readline(MAX_LINE_BYTES)
                if not line.endswith(b"\n"):
                    return          # Disconnected, or not a CT6 collector
                yield line.decode(errors="replace").rstrip("\n")

    def close(self):
        """@brief Disconnect. Safe to call from another thread, to end lines()."""
        sock, self._sock = self._sock, None
        if sock:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            sock.close()


def _pretty(line):
    """@return A JSON message indented over several lines (unchanged if it's not valid JSON)."""
    try:
        return json.dumps(json.loads(line), indent=4, ensure_ascii=False)
    except ValueError:
        return line


def print_json_stream(address, port, out, retry_secs=5):
    """@brief Print each message to out until CTRL C is pressed or out is closed. On a terminal the
              JSON is indented so that it's easy to read. If out is a pipe or a file each message is
              one line, so that it's easy for other programs to process. Reconnects if the collector is stopped and started. Status goes to stderr.
       @param address The address of the machine running the collector.
       @param port The JSON server's TCP port.
       @param out The stream to write to (normally stdout)."""
    def status(text):
        print(text, file=sys.stderr, flush=True)

    if not port:
        status("The JSON server is disabled (JSON_SERVER_PORT = 0 in the configuration).")
        return
    client = JSONStreamClient(address, port)
    pretty = out.isatty()
    waiting = False
    while True:
        try:
            client.connect()
        except OSError as ex:
            if not waiting:
                status(f"No JSON server on {client.address}:{client.port} ({ex}). Waiting for ct6_db_store or ct6_app to start...")
                waiting = True
            sleep(retry_secs)
            continue
        waiting = False
        status(f"Connected to {client.address}:{client.port}. Press CTRL C to stop.")
        try:
            for line in client.lines():
                try:
                    out.write((_pretty(line) if pretty else line) + "\n")
                    out.flush()
                except BrokenPipeError:
                    # E.g. piped into head. Stop Python complaining when it flushes stdout on exit.
                    os.dup2(os.open(os.devnull, os.O_WRONLY), out.fileno())
                    return
        except OSError:
            pass
        finally:
            client.close()
        status("Disconnected.")
        sleep(1)


class LatestJSONReader(object):
    """@brief Keeps the latest message from each CT6 unit, for a GUI to show.
              It only stays connected while get() is being called, so nothing is
              read when nobody is looking. Thread safe and shared by all GUI clients."""

    IDLE_SECS = 10          # Disconnect this long after the last get()
    RETRY_SECS = 3

    def __init__(self, address, port):
        self._address = address
        self._port = int(port or 0)
        self._lock = threading.Lock()
        self._messages = {}     # (UNIT_NAME, ASSY) -> message dict
        self._error = None
        self._wanted = 0
        self._running = False
        self._client = None

    def get(self, unit_name, assy):
        """@brief Get the latest message from a unit. Never blocks.
           @param unit_name The device name (UNIT_NAME) to find.
           @param assy The assembly label (ASSY) to look for if there's no match for the name.
           @return (message, error). message is a dict or None if none has been received yet.
                   error is None, or text explaining why messages can't be received."""
        if self._port <= 0:
            return None, "The JSON server port is set to 0 (disabled). Set JSON_SERVER_PORT using ct6_dash2 -c."
        with self._lock:
            self._wanted = time()
            if not self._running:
                self._running = True
                self._messages = {}
                self._error = None
                threading.Thread(target=self._run, daemon=True, name="json_stream_reader").start()
                threading.Thread(target=self._stop_when_idle, daemon=True, name="json_stream_idle").start()
            for index, value in ((0, unit_name), (1, assy)):
                if value:
                    for key, msg in self._messages.items():
                        if key[index] == value:
                            return msg, self._error
            return None, self._error

    def _idle(self):
        return time() - self._wanted > LatestJSONReader.IDLE_SECS

    def _stop_when_idle(self):
        """@brief Close the connection once nobody is looking (the reader may be blocked waiting for data)."""
        while True:
            sleep(1)
            with self._lock:
                if self._idle():
                    self._running = False
                    client, self._client = self._client, None
                    break
        if client:
            client.close()

    def _run(self):
        client = JSONStreamClient(self._address, self._port)
        with self._lock:
            self._client = client

        def active():
            with self._lock:
                return self._client is client

        while active():
            try:
                client.connect()
                if not active():
                    break               # Closed by _stop_when_idle() while connecting
                with self._lock:
                    self._error = None
                for line in client.lines():
                    self._add(client, line)
                error = "Disconnected from the JSON server"
            except (OSError, AttributeError) as ex:     # AttributeError: closed by _stop_when_idle()
                error = f"No connection to the JSON server ({ex})"
            with self._lock:
                if self._client is client:
                    self._error = f"{error} on {client.address}:{client.port}. " \
                                  "Check that ct6_db_store or ct6_app is running and up to date."
            if active():
                sleep(LatestJSONReader.RETRY_SECS)
        client.close()

    def _add(self, client, line):
        try:
            msg = json.loads(line)
        except ValueError:
            return
        if isinstance(msg, dict):
            with self._lock:
                if self._client is client:
                    self._messages[(msg.get("UNIT_NAME"), msg.get("ASSY"))] = msg
