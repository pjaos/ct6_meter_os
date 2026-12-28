# Using the built in server apps.
The server apps may be installed onto a Linux or Windows machine as
detailed [here](installers/README.md). The following instructions details how to use the ct6_db_store to read and store data to a mysql database. The ct6_dash app can then be used to display the energy usage data stored in the database.

## Setup a MYSQL server
Before starting the apps a MYSQL database is required to store the data from CT6 units. Details of how the MYSQL
database can be setup on windows and Linux platforms can be found [here](install_docker_and_mysql.md).

## ct6_db_store app
This application is responsible for sending messages to CT6 devices on your LAN and saving the responses from CT6 devices to the MYSQL database.

The ct6_db_store app can be started from the command line on Windows (Powershell window) and
Linux (terminal window) platforms.

Before using the ct6_db_store app it must be configured to connect to the MYSQL database.
Start the ct6_db_store app with the -c command line option as shown below to configure
the required settings.

```
ct6_db_store -c


INFO:  Loaded config from /home/username/.ct6DBStore.cfg
INFO:  Saved config to /home/username/.ct6DBStore.cfg
INFO:  ID  PARAMETER           VALUE
INFO:  1   ICONS_ADDRESS       127.0.0.1
INFO:  2   ICONS_PORT          22
INFO:  3   ICONS_USERNAME
INFO:  4   ICONS_SSH_KEY_FILE  /home/username/.ssh/id_rsa
INFO:  5   MQTT_TOPIC          HOME/#
INFO:  6   DB_HOST             192.168.0.22
INFO:  7   DB_PORT             3306
INFO:  8   DB_USERNAME         root
INFO:  9   DB_PASSWORD         changeme
INPUT: Enter 'E' to edit a parameter, or 'Q' to quit:
```

ID's  1,2,3 and 4 can be left at the default values or unset. They are not currently used.

ID 5  Should be set to 'HOME/#'.

ID 6  Should be set to the IP address of the Windows or Linux machine on your LAN.

ID 7  This can be left at 3306 unless the MYSQL docker container is setup for a different port.

ID 8  The database username can be left as root

ID 9  Ensure the password is set to the password used when the mysql docker container was created.

Once this has been completed 'Q' should be entered to quit the ct6_db_tool app.



Once the above configuration is complete the ct6_db_store app must be started without the -c
command line argument as shown below.

```
ct6_db_store
INFO:  Loaded config from /home/username/.ct6DBStore.cfg
INFO:  Saved config to /home/username/.ct6DBStore.cfg
INFO:  Creating Hour and Day tables...
INFO:  Connecting to 192.168.0.22:3306
INFO:  Connected
INFO:  Deleted CT6_SENSOR_MINUTE database table.
INFO:  Deleted CT6_SENSOR_HOUR database table.
INFO:  Deleted CT6_SENSOR_DAY database table.
INFO:  Created CT6_SENSOR_MINUTE table in Meter_Cupboard.
INFO:  Created CT6_SENSOR_HOUR table in Meter_Cupboard.
INFO:  Created CT6_SENSOR_DAY table in Meter_Cupboard.
INFO:  Creating derived tables in Meter_Cupboard.
INFO:  Took 7.0 seconds to write CT6_SENSOR_MINUTE table in Meter_Cupboard
INFO:  Took 0.1 seconds to write CT6_SENSOR_HOUR table in Meter_Cupboard
INFO:  Took 0.0 seconds to write CT6_SENSOR_DAY table in Meter_Cupboard
INFO:  Created CT6_SENSOR_MINUTE_INDEX in Meter_Cupboard.
INFO:  Created CT6_SENSOR_HOUR_INDEX in Meter_Cupboard.
INFO:  Created CT6_SENSOR_DAY_INDEX in Meter_Cupboard.
INFO:  Took 9.0 seconds to create derived tables in Meter_Cupboard
INFO:  Derived tables created.
INFO:  Disconnected from 192.168.0.22:3306
INFO:  Connected to MySQL server.
INFO:  Sending AYT messages.
INFO:  Listening on UDP port 29340
INFO:  Found device on 192.168.0.34
```

The ct6_db_store is now storing data it receives from CT6 units. If multiple units are found they will be
stored in different databases. The name of each database will be the configured name of the CT6 device.

To see the JSON messages received from the CT6 units, leave ct6_db_store running and enter the following in another terminal window.

```
ct6_db_store --json
```

The messages are printed, indented to make them easy to read, until CTRL C is pressed. If the output is piped to another program or redirected to a file, each
message is on one line instead. Only the JSON messages are sent to stdout,
E.G to see the active power on CT1 of each unit

```
ct6_db_store --json | jq -c '[.UNIT_NAME, .CT1.PRMS]'
```

The messages are available on TCP port 29341. By default only programs on the same computer can connect. The JSON_SERVER_ADDRESS and JSON_SERVER_PORT
configuration parameters (ct6_db_store -c) change this. Set the port to 0 to turn it off.


# ct6_dash2 dashboard
ct6_dash2 is a web dashboard for viewing the data saved from your CT6 devices. It reads either the sqlite
databases saved by ct6_app or the MySQL databases saved by ct6_db_store. It uses its own config file and TCP port (10001 by default) so it can run
alongside ct6_dash.

![ct6_dash2 showing a day of power data](images/ct6_dash2_power.png "ct6_dash2 power plot")

The screenshots on this page show simulated data for a house with two CT6 devices (Meter_Cupboard and Garage), solar panels, a
battery, a heat pump and an EV charger. The electricity rates are examples.

- [Starting ct6_dash2](#starting-ct6_dash2)
- [Power and other plots](#power-and-other-plots)
- [Energy totals, costs and solar use](#energy-totals-costs-and-solar-use)
- [Live readings](#live-readings)
- [Daily and monthly energy](#daily-and-monthly-energy)
- [Comparing with an earlier period](#comparing-with-an-earlier-period)
- [Zooming in](#zooming-in)
- [Heat pump use](#heat-pump-use)
- [Other features](#other-features)

## Starting ct6_dash2
ct6_dash2 only displays data, so either ct6_app or ct6_db_store must be running to collect new data from your CT6 devices.

- If you use ct6_app, start ct6_dash2 with the folder that holds its databases. On Linux the default is shown below.

```
ct6_dash2 --sqlite ~/.config/ct6_app
```

  To avoid entering this each time, run 'ct6_dash2 -c' and set DB_BACKEND to sqlite. You can then start it using 'ct6_dash2' alone.

- If you use ct6_db_store, enter the details of your MySQL server first, then start ct6_dash2.

```
ct6_dash2 -c
ct6_dash2
```

A web browser opens showing the dashboard. Use the -n command line option if you don't want this, for example on a server.
To use ct6_dash2 from a phone, tablet or another PC in your house, browse to port 10001 on the computer running it
(E.G http://192.168.0.23:10001).

To start ct6_dash2 automatically when a Linux computer starts, use the --enable_auto_start command line option.

## Power and other plots
Each CT6 device has its own tab. Select a date range with one of the preset buttons (Today, Last week, This year etc) or enter the
start and stop dates and times. Click a name above the plot to hide or show that CT.

As well as active, reactive and apparent power, you can plot power factor, AC voltage, AC frequency, the CT6 device temperature and its WiFi signal strength.

## Energy totals, costs and solar use
The lines above the plot show the kWh for each CT, the cost of your electricity, and how much of your solar generation you used. Click them to open the
full tables.

![ct6_dash2 kWh, cost and solar and battery tables](images/ct6_dash2_costs.png "ct6_dash2 kWh, cost and solar tables")

To see costs, select 'Tariff & CT roles', enter your electricity rates and select the CT that measures your grid connection. You can also
select the CTs that measure your EV charger, solar panels and battery. These can be on different CT6 devices.

- Peak, off-peak and export rates and the standing charge can each change from a date you enter.
- If your tariff gives you the off-peak rate whenever your EV is charging, costs can allow for this.

The costs are estimates. They may differ slightly from your electricity bill.

![ct6_dash2 tariff and CT roles settings](images/ct6_dash2_tariff.png "ct6_dash2 tariff and CT roles")

## Live readings
The Live tab shows the latest readings from all your CT6 devices and plots the last 15 minutes. It updates every 2 seconds. The coloured dot beside
each name shows if the device is still sending data.

![ct6_dash2 Live tab](images/ct6_dash2_live.png "ct6_dash2 Live tab")

## Daily and monthly energy
The Energy plot shows the kWh for each CT as a bar for each day or month. By default, imported energy is above zero and exported
energy is below.

![ct6_dash2 energy for each month of a year](images/ct6_dash2_energy.png "ct6_dash2 monthly energy")

## Comparing with an earlier period
'Compare with' draws the previous period, the week before or the year before as dashed lines. Below, a day with broken cloud is compared with
the sunny day before it. Only the Grid and Solar CTs are shown.

![ct6_dash2 comparing grid and solar power on two days](images/ct6_dash2_compare.png "ct6_dash2 comparing two days")

## Zooming in
Zoom in using the mouse wheel, the slider under the plot or the zoom button at the top right of the plot. More detailed data, down to about one reading
a second, is loaded for the part you are looking at.

![ct6_dash2 zoomed in, showing per second data](images/ct6_dash2_zoom.png "ct6_dash2 zoomed in")

## Heat pump use
If one of your CTs measures a heat pump or air conditioner, the Heat pump tab shows how many hours it ran and the kWh it used each day, with a table of
monthly totals. Days are shown as heating or cooling depending on the month. You can set which months are cooling months.

![ct6_dash2 Heat pump tab](images/ct6_dash2_heat_pump.png "ct6_dash2 Heat pump tab")

## Other features
- Download CSV saves the data you are viewing to a file that can be opened in a spreadsheet.
- Find Peak Day finds the day with the highest kWh for a CT, either used or generated.
- Gaps in the data are shown as breaks in the plot lines.
- Your display settings are remembered the next time you open the dashboard.
- A login can be required. Set SERVER_LOGIN using 'ct6_dash2 -c' and add users with the ct6_dash_mgr app.
- A light theme can be selected using the button at the top right of the page.

![ct6_dash2 light theme](images/ct6_dash2_light.png "ct6_dash2 light theme")







## Old ct6_dash app
Once the ct6_db_store app is running the ct6_dash (dashboard) app can be used to start a webserver that
provides GUI access to the data.

Before using the ct6_dash app it must be configured to connect to the MYSQL database.
Start the ct6_dash app with the -c command line options as shown below to configure
the required settings.

```
ct6_dash -c
INFO:  Loaded config from /home/username/.ct6Dash.cfg
INFO:  Saved config to /home/username/.ct6Dash.cfg
INFO:  ID  PARAMETER                 VALUE
INFO:  1   DB_HOST                   192.168.0.22
INFO:  2   DB_PORT                   3306
INFO:  3   DB_USERNAME               root
INFO:  4   DB_PASSWORD               changeme
INFO:  5   LOCAL_GUI_SERVER_ADDRESS  192.168.0.23
INFO:  6   LOCAL_GUI_SERVER_PORT     10000
INPUT: Enter 'E' to edit a parameter, or 'Q' to quit:
```

1 = The host address of the machine running the MYSQL database.

2 = The TCP port number to connect to the database.

3 = The username of the database.

4 = The password for access to the database.

5 = The address of the local machine on your LAN.

6 = The TCP port number to present the web server on.


Once this has been completed 'Q' should be entered to quit the ct6_dash app.



Once the above configuration is complete the ct6_dash app must be started without the -c
command line argument as shown below.

```
ct6_dash
INFO:  Loaded config from /home/username/.ct6Dash.cfg
INFO:  Saved config to /home/username/.ct6Dash.cfg
INFO:  Connected to MySQL server.
```

When the above command issued a local web browser will be automatically started and connected to the ct6_dash webserver.

![alt text](images/ct6_dash.png "ct6_dash")