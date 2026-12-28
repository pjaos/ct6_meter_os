# CT6 Applications
The CT6 hardware is responsible for measuring the bi directional power from
up to 6 CT sensors.

Before using the CT6 apps detailed below you must setup your CT6 device as detailed [here](setting_up_ct6_units.md).

- Mode 1
This is the normal operating mode.

   - The ct6_dash2 app is the latest dashboard app that can show the data saved by either the ct6_app or the ct6_db_store app. See [ct6_dash2 dashboard](#ct6_dash2-dashboard) below for screenshots of what it can do.

  - The ct6_app will detect CT6 devices on the LAN, save the data to a database (sqlite) and present
    a GUI (via a web server) to allow you to view current and historical CT6 data. This is
    the easiest way to get up an running with a CT6 device.
    Once the CT6 device is connected to your WiFi network simply start the ct6_app and energy usage
    data is stored and can be viewed using a web browser on the same or another PC (tablet or phone) in your house.
    It is possible (using the -c command line option and ct6_dash_mgr tool) to configure the ct6_app tool so that
    credentials (username and password pairs) are required to log into the web interface if you wish to control access to this data.

   - Click [here](mode_1_mysql_db_and_dashboard.md) if you wish to have a more scalable system the ct6_db_store app will detect CT6 devices on the LAN, save the data to a mysql database and the ct6_dash app will display a similar interface to the ct6_app.


- Mode 2
   - Send data to an MQTT server to integrate with other systems. In this case the CT6 device must be configured to send data to an MQTT server. Details of how to configure a CT6 device can be found [here](setting_up_ct6_units.md). The ability to send data to an MQTT server
     allows integration with other systems (E.G [ioBroker](https://www.iobroker.net/)).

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

Select JSON beside a device to see the raw JSON messages received from it. These come from the ct6_db_store or ct6_app that is running, not from
the database. If that is on a different computer to ct6_dash2

- On the computer running ct6_db_store or ct6_app, set JSON_SERVER_ADDRESS to 0.0.0.0 using the -c command line option. There is no login, so only do this on a network you trust.
- On the computer running ct6_dash2, set JSON_SERVER_ADDRESS to the address of the other computer using 'ct6_dash2 -c'.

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
- Find Peak Day finds the day with the highest kWh for a CT, either used or generated. You can limit it to part of the day, E.G outside your cheap rate period, and to import or export only.
  Select kW to find the highest power instead, and when it was.
- Gaps in the data are shown as breaks in the plot lines.
- Your display settings are remembered the next time you open the dashboard.
- A login can be required. Set SERVER_LOGIN using 'ct6_dash2 -c' and add users with the ct6_dash_mgr app.
- A light theme can be selected using the button at the top right of the page.

![ct6_dash2 light theme](images/ct6_dash2_light.png "ct6_dash2 light theme")
