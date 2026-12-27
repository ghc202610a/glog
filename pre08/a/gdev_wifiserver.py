#! /usr/bin/env python
# -*- coding: UTF-8 -*-

"""
WiFiServer - calling external WiFiServer Devices
NOTE: the external device acts as a http-server: you have to 'browse' it for data
      Examples: Tasmota Energy Plug, I2C sensors, GLDS (see GeigerLog Manual)
"""

###############################################################################
#    This file is part of GeigerLog.
#
#    GeigerLog is free software: you can redistribute it and/or modify
#    it under the terms of the GNU General Public License as published by
#    the Free Software Foundation, either version 3 of the License, or
#    (at your option) any later version.
#
#    GeigerLog is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU General Public License for more details.
#
#    You should have received a copy of the GNU General Public License
#    along with GeigerLog.  If not, see <http://www.gnu.org/licenses/>.
###############################################################################

### Devel version
### Tasmota 15.2.0.2 (a9e75e7-safeboot) by Theo Arends
###
### Regular version???
### Tasmota 15.2.0 (release-tasmota32) by Theo Arends

### Using esptool:
#   https://tasmota.github.io/docs/Esptool/
#   downloaded: 'tasmota32.factory.bin'
#   do NOT use '.py' extension on esptool! it is deprecated and will be removed
#   esptool write-flash 0x0 ~/Code/Tasmota/tasmota32.factory.bin
#   esptool write-flash 0x0 ~/Code/Tasmota/Devel/tasmota32.factory.bin
#
# for my c5:
#   esptool write-flash 0x0 /home/ullix/geigerlog/geigerlog/__Tasmota&Berry/2026-01-02/tasmota32c5.factory.bin
#   change into dir:
#   esptool write-flash 0x0 tasmota32c5.factory.bin


__author__          = "ullix"
__copyright__       = "Copyright 2016 - 2026"
__credits__         = [""]
__license__         = "GPL3"

from gsup_utils   import *
import gsup_sql


def initWiFiServer():
    """Initialize WiFiServer"""

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    ### set device name
    g.Devices["WiFiServer"][g.DNAME] = "WiFiServer"


    # assemble WiFiServerList
    connectedSrv = 0                                                # count of connected Server
    g.WiFiServerUrls = []
    for wslIndex in range(len(g.WiFiServerList)):
        if g.WiFiServerList[wslIndex]["DevActiv"]:                  # is WiFiServer activated?
            DevCat      = g.WiFiServerList[wslIndex]["DevCat"]
            DevType     = g.WiFiServerList[wslIndex]["DevType"]
            DevName     = g.WiFiServerList[wslIndex]["DevName"]
            DevUrl      = geturl(wslIndex)
            currentWS   = f"#{wslIndex:<2d}{DevCat} {DevType}: "
            dprint(defname, f"{currentWS} Trying url: {DevUrl}")

            defnameW = defname + currentWS

            success, imsg, DevName, DevID = initWiFiServerDev(wslIndex)
            if success:
                g.WiFiServerList[wslIndex]["DevConnect"] = True
                g.WiFiServerList[wslIndex]["DevName"]    = DevName
                g.WiFiServerList[wslIndex]["DevID"]      = DevID
                connectedSrv += 1

                msg = f"ID: {DevID:15s} at {DevUrl}"
                gdprint(defnameW, msg)
                fprint(f"<green>{currentWS:24s}{msg}")

            else:
                g.WiFiServerList[wslIndex]["DevConnect"] = False

                msg = f"FAILURE - {imsg}"
                fprint(f"<red>{currentWS:24s}{msg}")

            # print()

    # rdprint(defname, f"len(g.WiFiServerList): {len(g.WiFiServerList)}")
    # for wsl in g.WiFiServerList:
    #     rdprint(defname, "WiFiServerList: ", wsl)
    #     print()

    ### combine variables from all CONNECTED WiFiServers
    VarsCombo = ""
    for wsl in g.WiFiServerList:
        if wsl["DevConnect"]:    VarsCombo += wsl["DevVars"] + ","
    # dprint(defnameW, f"VarsCombo:  '{VarsCombo}'  {type(VarsCombo)}")

    ### sort Vars in GeigerLog order into list; ignore "None"
    g.WiFiServerVariables = []
    for vname in g.VarsCopy:
        # iydprint(defnameW, f"vname: {vname}")
        if vname in VarsCombo.split(","):
            g.WiFiServerVariables.append(vname)
    # cdprint(defnameW, f"{currentWS} WiFiServerVariables: {g.WiFiServerVariables}")

    if connectedSrv > 0:   # at least 1 connected?
        # connected
        g.Devices["WiFiServer"][g.CONN] = True
        msg = ""
        gdprint(defname, f"Init complete with {connectedSrv} WiFiServer connected")
        WFSVars = ",".join(v for v in g.WiFiServerVariables)
        g.WiFiServerVariables = setLoggableVariables("WiFiServer", WFSVars)
        # gdprint(defnameW, f"Overall Variables: {g.WiFiServerVariables}")

        dprint(defnameW, f"WiFiServer List:")
        chunk = 125
        for wslIndex, wsl in enumerate(g.WiFiServerList):
            swsl = str(wsl)
            if wsl["DevConnect"]:
                dprint(f"{" "*3}WiFiServer #{wslIndex} connected  {swsl[0:chunk]}")
                loop = 1
                while True:
                    newstart = chunk * loop
                    newstop  = chunk * (loop + 1)
                    print(f"{" "*60}{swsl[newstart : newstop]}")
                    if newstop > len(swsl):  break
                    loop += 1

            else:
                dprint(f"{" "*3}WiFiServer #{wslIndex} NOT cnctd  {swsl[0:chunk]}")
                loop = 1
                while True:
                    newstart = chunk * loop
                    newstop  = chunk * (loop + 1)
                    print(f"{" "*60}{swsl[newstart : newstop]}")
                    if newstop > len(swsl):  break
                    loop += 1

    else:
        # none connected
        g.Devices["WiFiServer"][g.CONN] = False
        msg = "No connection to any WiFiServer Device"
        rdprint(defname, msg)

    setIndent(0)

    return msg


def cleanupWiFiServer(ctype = "Dummy", message=""):
    """Update Comments in DataBase for each WiFiServer"""

    defname  = gd(sys._getframe().f_code.co_name)
    dprint(defname, message)

    returnmsg = f"WiFiServer: Update DataBase"

    for wslIndex in range(len(g.WiFiServerList)):
        if g.WiFiServerList[wslIndex]["DevActiv"]:                  # is WiFiServer activated?
            DevCat      = g.WiFiServerList[wslIndex]["DevCat"]
            DevType     = g.WiFiServerList[wslIndex]["DevType"]
            DevName     = g.WiFiServerList[wslIndex]["DevName"]
            DevUrl      = geturl(wslIndex)
            currentWS   = f"#{wslIndex:<2d} '{DevCat}'  '{DevType}'  '{DevName}'  '{DevUrl}'"

            # send comment to the DB
            ctype       = "COMMENT"
            cJulianday  = getTimeJulian()
            cinfo       = f"WiFiServer: {currentWS}"
            gsup_sql.DB_insertComments(g.logConn, [[ctype, cJulianday, cinfo]])

    return returnmsg


def initWiFiServerDev(wslIndex):
    """
    Initialize the designated external device
    return: success, initMsg, DevName, DevID
    """

    defname  = gd(sys._getframe().f_code.co_name)
    success  = False
    initMsg  = ""
    statusSNS = "SNS undefined"

    DevCat   = g.WiFiServerList[wslIndex]["DevCat"]
    DevType  = g.WiFiServerList[wslIndex]["DevType"]
    DevUrl   = geturl(wslIndex)
    DevName  = "NAME UNDEFINED"
    DevID    = "ID UNDEFINED"

    defname += f"#{wslIndex} DCat: '{DevCat}'  DType: '{DevType}'   "
    # dprint(defname)

    try:
        ### Tasmota Energy (Plug)
        if DevCat == "Tasmota" and DevType == "ENERGY":
            success, initMsg, DevName, DevID, statusSNS = getI2CInit(DevUrl, DevCat, DevType)
            DevName = "Tasmota Energy (Plug)"

        ### Tasmota Geiger Counter
        elif DevCat == "Tasmota" and DevType == "GEIGER":
            success, initMsg, DevName, DevID, statusSNS = getGeigerInit(DevUrl, DevCat, DevType)
            ### {"Name":"Tasmota Base (C5-16MiB)", "ID":"tasmota_EDA3AC"}}
            # DevName = "Tasmota Geiger Counter"

        ### Tasmota native LM75AD Temperature
        elif DevCat == "Tasmota" and DevType == "LM75AD":
            success, initMsg, DevName, DevID, statusSNS = getI2CInit(DevUrl, DevCat, DevType)
            DevName = "Tasmota Temperature"

        ### Tasmota Berry BER_LM75B Temperature (Berry programmed)
        elif DevCat == "Tasmota" and DevType == "BER_LM75B":
            success, initMsg, DevName, DevID, statusSNS = getI2CInit(DevUrl, DevCat, DevType)
            DevName = "Tasmota Temperature"

        ### Tasmota native BME280 Temperature, Pressure, Humidity, DewPoint
        elif DevCat == "Tasmota" and DevType == "BME280":
            success, initMsg, DevName, DevID, statusSNS = getI2CInit(DevUrl, DevCat, DevType)
            DevName = "Tasmota TempPressHumid"

        ### Tasmota native BH1750 for Light intensity visible Light
        elif DevCat == "Tasmota" and DevType == "BH1750":
            success, initMsg, DevName, DevID, statusSNS = getI2CInit(DevUrl, DevCat, DevType)
            DevName = "Tasmota Visible Light"

        ### Tasmota Berry BER_BH1750 for Light intensity visible Light (Berry programmed)
        elif DevCat == "Tasmota" and DevType == "BER_BH1750":
            success, initMsg, DevName, DevID, statusSNS = getI2CInit(DevUrl, DevCat, DevType)
            DevName = "Tasmota Visible Light"

        ### Tasmota Berry BER_GDK101 devices (Berry programmed)
        elif DevCat == "Tasmota" and DevType == "BER_GDK101":
            success, initMsg, DevName, DevID, statusSNS = getI2CInit(DevUrl, DevCat, DevType)
            DevName = "Tasmota Geiger PinD."

        ### Tasmota Berry BER_RADSENSE devices (Berry programmed)
        elif DevCat == "Tasmota" and DevType == "BER_RADSENSE":
            success, initMsg, DevName, DevID, statusSNS = getI2CInit(DevUrl, DevCat, DevType)
            DevName = "Tasmota Geiger RadSense"

        ### Tasmota Poisson
        elif DevCat == "Simul" and DevType == "POISSON":
            DevName = "Poisson Simulator"
            DevID   = "Simul"
            success = True
            initMsg = f"Initialized {DevType}"

        ### GLDS devices
        elif DevCat == "GLDS" and (DevType == "GMCserver"   or
                                   DevType == "SimulServer" or
                                   DevType == "PulseServer" or
                                   DevType == "RaspiServer")   :
            ### getting DeviceName
            response, rmsg, rdur1, rdur2 = getTasmotaResponse(DevUrl, "")
            if response > "":   DevName = getGLDSdevicename(response)
            else:               DevName = "No Name"

            ### getting ID
            response, rmsg, rdur1, rdur2 = getTasmotaResponse(DevUrl, "/id")
            if response > "":   DevID = response
            else:               DevID = "No ID"

            success  = True
            initMsg  = f"Initialized {DevType}"

        else:
            DevName = f"No DevType: {DevType}"
            DevID   = f"No ID"
            success = False
            initMsg = f"Unknown Device: {DevType}"

        ### gilt für alle devices
        breaker = " " if len(statusSNS) < 100 else "\n"
        # msg = defname + f"statusSNS:\n{statusSNS}"
        msg = defname + f"statusSNS:{breaker}'{statusSNS}'"
        if not success: rdprint(msg)

    except Exception as e:
        exceptPrint(e, defname)

    return success, initMsg, DevName, DevID


def getGeigerInit(url, DevCat, DevType):
    """Verify that DevType exists and initiate it if necessary"""

    defname = gd(sys._getframe().f_code.co_name)

    DevName   = "No Name"
    DevID     = "No ID"
    initMsg   = "No Msg"
    response  = ""
    jresponse = "No JResponse"
    success   = False

    try:
        ### get GeigerLog ID: DevName and DevID for Tasmota Geiger Devices
        ### with web call url + '/glid'
        # {
        # "DevInfo": {
        #     "Name": "Tasmota Base",
        #     "ID": "tasmota_E1E2F4"
        # }
        # }
        response, rmsg, rdur1, rdur2 = getTasmotaResponse(url, "/glid")
        # iydprint(defname, f"response on glid: >>{response}<<")

        if response > "":
            try:
                jresponse = json.loads(response)
                # iydprint(defname, "glid\n", json.dumps(jresponse, indent=3))   # pretty print
            except Exception as e:
                success   = False
                exceptPrint(e, f"getting DevName and DevID:  FAILED json.loads(response):\n{response}")
            else:
                success   = True
                initMsg   = "Ok"
                DevName   = jresponse["DevInfo"]["Name"]
                DevID     = jresponse["DevInfo"]["ID"]
        else:
            ### empty response
            success   = False
            initMsg   = f"Empty response from url: {url}  DevType: {DevType}"

    except Exception as e:
        success   = False
        exceptPrint(e, defname + f"getting DevName and DevID: url: {url}  DevCat: {DevCat}  DevType: {DevType}  response: {response}")

    return success, initMsg, DevName, DevID, jresponse


### use for Non-Geiger ONLY
def getI2CInit(url, DevCat, DevType):
    """Verify that DevType exists and initiate it if necessary"""

    ### for Tasmota Energy (Plug) Devices
    # "StatusSNS": {
    #     "Time": "2026-01-03T10:55:03",
    #     "ENERGY": {
    #         "TotalStartTime": "2025-11-12T08:56:02",
    #         "Total": 0.771,
    #         "Yesterday": 0.014,
    #         "Today": 0.006,
    #         "Power": 0.0,
    #         "ApparentPower": 0.0,
    #         "ReactivePower": 0.0,
    #         "Factor": 0.0,
    #         "Voltage": 232.0,
    #         "Current": 0.0
    #     }
    # },

    ### for Tasmota I2C and Geiger  Devices
    # "StatusSNS": {
    #     "Time": "2026-01-03T10:55:03.386",
    #     "COUNTER": {
    #         "C1": 7
    #     },
    #     "BME280": {
    #         "Temperature": 22.7,
    #         "Humidity": 28.3,
    #         "DewPoint": 3.4,
    #         "Pressure": 993.4
    #     },
    #     "BH1750": {
    #         "Illuminance": 66
    #     },
    #     "LM75AD": {
    #         "Temperature": 22.2
    #     },
    #     "BER_LM75B": {
    #         "Temperature": 22.25
    #     },
    #     "BER_BH1750": {
    #         "Illuminance": 66.7
    #     },
    #     "BER_GDK101": {
    #         "Rad1m": 3.48,
    #         "Rad10m": 4.23,
    #         "Status": 2,
    #         "Vibration": 0,
    #         "MeasTime": 10.33,
    #         "Firmware": 0.6
    #     },

    #     "PressureUnit": "hPa",
    #     "TempUnit": "C"
    # },


    defname = gd(sys._getframe().f_code.co_name)

    DevName   = "No Name"
    DevID     = "No ID"
    initMsg   = "No Msg"
    success   = False

    try:
        ### get DevName and DevID
        response, rmsg, rdur1, rdur2 = getTasmotaResponse(url, "/cm?cmnd=status")   # status has info on DevName and DevID
        # irdprint(defname, f"DevType: {DevType}  response on cmd: 'status' : \n{response}")
        if response > "":
            try:
                jresponse = json.loads(response)
                # iydprint(defname, "Status\n", json.dumps(jresponse, indent=3))   # pretty print
            except Exception as e:
                success   = False
                exceptPrint(e, f"getting DevName and DevID:  FAILED json.loads(response):\n{response}")
            else:
                success   = True
                initMsg   = "Ok"
                DevName   = jresponse["Status"]["DeviceName"]        # like: "DeviceName":"Tasmota Geiger Counter"
                DevID     = jresponse["Status"]["Topic"]             # like: "Topic":"tasmota_E1E2F4"
        else:
            ### empty reponse
            success   = False
            initMsg   = f"Empty response from url: {url}  DevType: {DevType}"

    except Exception as e:
        success   = False
        exceptPrint(e, defname + f"getting DevName and DevID: url: {url}  DevCat: {DevCat}  DevType: {DevType}  response: {response}")

    return success, initMsg, DevName, DevID, jresponse


#Geiger RadSense
def getRadSenseResponse(url, DevType):
    """get data from DevType at url"""

    start = time.time()

    defname   = gd(sys._getframe().f_code.co_name)
    DataMsg   = "Not set"
    statusSNS = ""
    success   = False

    try:
        response, rmsg, rdur1, rdur2 = getTasmotaResponse(url, "/cm?cmnd=radsensedata")
        # irdprint(defname, f"response:\n{response}")
        if response == "":
            # failure to get data
            rdprint(defname, "Breaking, because response is empty")
            DataMsg     = "Empty response"
            statusSNS   = ""
            return success, DataMsg, statusSNS

        ### ok, got data
        try:
            jresponse = json.loads(response)
            iydprint(defname, f"{url} 'radsensedata' {DevType}:\n", json.dumps(jresponse, indent=3)) # pretty print
            statusSNS = jresponse
        except Exception as e:
            exceptPrint(e, DataMsg)
            DataMsg   = f"{defname}{DevType} {url} bad response getting data - Response:\n'{response}"
            statusSNS = ""
        else:
            success   = True
            DataMsg   = f"DevType: {DevType:15s}  {url}"

    except Exception as e:
        exceptPrint(e, defname + f"url: {url}  DevType: {DevType}")

    Dur = 1e3 * (time.time() - start)
    cdprint(defname, f"Dur: {Dur:0.1f} ms")

    return success, DataMsg, statusSNS


#geiger (Tasmota as Geiger Counter)
def getGeigerResponse(url, DevType):
    """get data from DevType at url"""

    start = time.time()

    defname   = gd(sys._getframe().f_code.co_name)
    DataMsg   = "Not set"
    statusSNS = ""
    success   = False

    try:
        # response, _, _, _ = getTasmotaResponse(url, "/cm?cmnd=gldata")
        # response, _, _, _ = getTasmotaResponse(url, "/cm?cmnd=_gldata")  # ergibt Ausführung OHNE Log-Print aber auch ohne return :-()
        response, _, _, _ = getTasmotaResponse(url, "/gldata")
        # irdprint(defname, f"response:\n'{response}'")

        if response == "":
            ### failure to get data
            rdprint(defname, "Breaking, because response is empty")
            DataMsg = "Empty Geiger response"

        else:
            ### ok, did get data
            try:
                jresponse = json.loads(response)
                # iydprint(defname, f"{url} 'gldata' {DevType}:\n", jresponse)                     # simple print
                iydprint(defname, f"{url} 'gldata' {DevType}:\n", json.dumps(jresponse, indent=3)) # pretty print
                statusSNS = jresponse["GEIGER"]
            except Exception as e:
                DataMsg   = f"{defname}{DevType} {url} bad response getting data - Response:\n'{response}"
                exceptPrint(e, DataMsg)
                statusSNS = ""
            else:
                success   = True
                DataMsg   = f"DevType: {DevType:15s}  {url}"

    except Exception as e:
        exceptPrint(e, defname + f"url: {url}  DevType: {DevType}")

    Dur = 1e3 * (time.time() - start)
    cdprint(defname, f"Dur: {Dur:0.1f} ms")

    return success, DataMsg, statusSNS


#tasmota  (Non-Geiger Data)
def getTasmotaData(url, DevType):
    """get data from DevType at url"""

    start = time.time()

    defname   = gd(sys._getframe().f_code.co_name)
    DataMsg   = "Not set"
    statusSNS = ""
    success   = False

    try:
        if not url in g.WiFiServerUrls:
            response, rmsg, rdur1, rdur2 = getTasmotaResponse(url, "/cm?cmnd=status%2010")
            # response, rmsg, rdur1, rdur2 = getTasmotaResponse(url, "/cm?cmnd=br%20tasmota.read_sensors()")
            g.WiFiServerUrls.append(url)
            g.WiFiServerResp.append(response)
            printInfo = True
        else:
            index     = g.WiFiServerUrls.index(url)
            response  = g.WiFiServerResp[index]
            printInfo = False

        if response == "":
            # failure to get data
            rdprint(defname, "Breaking, because response is empty")
            DataMsg     = "Empty response"
            statusSNS   = ""
            return success, DataMsg, statusSNS

        ### ok, got data
        try:
            jresponse = json.loads(response)
            statusSNS = jresponse["StatusSNS"]
            if g.debug:
                sns4print = statusSNS[DevType]
                iydprint(defname, f"{url} 'Status 10' {DevType}:\n", json.dumps(sns4print, indent=3)) # pretty print
        except Exception as e:
            exceptPrint(e, DataMsg)
            DataMsg   = f"{defname}{DevType} {url} bad response getting data - Response:\n'{response}"
            statusSNS = ""
        else:
            success   = True
            DataMsg   = f"DevType: {DevType:15s}  {url}"

    except Exception as e:
        exceptPrint(e, defname + f"url: {url}  DevType: {DevType}")

    Dur = 1e3 * (time.time() - start)

    return success, DataMsg, statusSNS


def geturl(wslIndex):

    defname = gd(sys._getframe().f_code.co_name)

    IP     = g.WiFiServerList[wslIndex]["DevIP"]
    port   = g.WiFiServerList[wslIndex]["DevPort"]
    url    = f"http://{IP}:{port}"

    return url


def getGLDSdevicename(response):
    """extract the DevName from a GLDS response"""

    defname = gd(sys._getframe().f_code.co_name)

    try:
        index1, index2 = -1, -1
        index1 = response.find("<h1 DeviceName>")
        if index1 >= 0:
            index2  = response.find("</h1>", index1)
            if index2 >= 0:
                DevName = response[index1 + 15: index2 ]
        # iydprint(defname, f"index1: {index1}  index2: {index2}")
    except Exception as e:
        exceptPrint(e, "Extract GLDS DeviceName")

    return DevName


def terminateWiFiServer():
    """terminating all connections"""
    # nothing has to be done; the httpserver is off by default

    defname     = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    g.Devices["WiFiServer"][g.CONN] = False
    g.WiFiServerUrls  = []                 # the url already called
    g.WiFiServerResp  = []                 # the statusSNS of that call

    dprint(defname + "Terminated")
    setIndent(0)


def getTasmotaResponse(url, GET, dtype="string"):
    """get response on url + GET; response is string; it is empty on failure"""

    start     = time.time()

    defname   = gd(sys._getframe().f_code.co_name)
    FullURL   = url + GET
    errortext = ""              # aka no error
    response  = ""
    success   = False
    Dur       = g.NAN
    pageDur   = g.NAN

    try:
        with urllib.request.urlopen(FullURL, timeout=g.WiFiServerTimeout) as page:
            pagestart = time.time()
            response  = page.read()                         # type(response) = <class 'bytes'>
            # gdprint(defname, f"response: '{response}' ")
            pageDur   = 1e3 * (time.time() - pagestart)     # ms - page read-only; excluding all setup

    except urllib.error.URLError as e:
        exceptPrint(e, defname + f"'URLError'  {FullURL}")
        errortext = f"URLError '{e.reason}'"
    except TimeoutError as e:
        exceptPrint(e, defname + f"'Timeout Error'  {FullURL}")
        errortext = f"TimeoutError  '{e}'"
    except urllib.error.HTTPError as e:
        exceptPrint(e, defname + f"'HTTPError' {FullURL}")
        errortext = f"HTTPError '{e.reason}'"
    except OSError as e:
        exceptPrint(e, defname + f"'OSError'   {FullURL}")
        errortext = f"OSError e: '{e}'"
    except Exception as e:
        exceptPrint(e, defname + f"'Other Error'  {FullURL}")
        errortext = f"Other e: '{e}'"
    else:
        if dtype == "string":
            response = response.decode("UTF-8", errors='replace')    # type(response) = <class 'str'>
        success = True

    # if errortext > "":  irdprint(f"errortext: '{errortext}'")

    Dur     = 1e3 * (time.time() - start)

    if success and dtype == "string":
        ### printing to log
        chunk = 170

        lenfu = len(FullURL)
        if   lenfu > chunk: pFullURL = f"{FullURL[0:chunk]} ... (showing {chunk} of {lenfu} chars)"
        elif lenfu == 0   : pFullURL = "<empty>"
        else:               pFullURL = FullURL

        ovhd = (Dur - pageDur)   # ms
        cdprint(defname, f"command:  {pFullURL} Durs: Total: {Dur:0.0f} ms  Page: {pageDur:0.0f} ms  Ovhd: {ovhd:0.0f} ms")

        lenrs = len(response)
        if   lenrs > chunk: presponse = f"(showing {chunk} of {lenrs} chars):\n{response[0:chunk]} ... "
        elif lenrs == 0   : presponse = "<empty>"
        else:               presponse = response

        cdprint(defname, f"response {presponse}")

        ### reporting errors
        if errortext > "":
            if "Timeout" in errortext :
                color = "<red>"
                QueueSound("alarm")
            elif "timed out" in errortext :
                color = "<magenta>"
                QueueSound("geiger")
            else:
                color = "<black>"
            QueuefPrint(f"{stime()} {Dur:0.0f} ms  {errortext}  {FullURL}", color=color)

    return response, FullURL, Dur, pageDur


# get ALL data from ALL connected WiFiServer devices
def getAllValWFS(varlist):
    """Read data from all connected WiFiServer devices"""
    ### NOTE: varlist is ignored; individual vars for devices is used

    defname = gd(sys._getframe().f_code.co_name)
    alldata = {}
    g.WiFiServerUrls = []
    g.WiFiServerResp = []

    for wslIndex in range(len(g.WiFiServerList)):
        device = g.WiFiServerList[wslIndex]
        # irdprint(defname, f"device: {device}")
        cat    = device["DevCat"]
        dtype  = device["DevType"]
        url    = geturl(wslIndex)
        vars   = device["DevVarsList"]
        if device["DevConnect"]:  alldata = {**alldata, **getValWFS(DevCat=cat, DevType=dtype, url=url, varlist=vars, wslIndex=wslIndex)}

    return alldata


# get data from single WiFiServer device
def getValWFS(DevCat, DevType, url, varlist, wslIndex):
    """Read all data from a single WiFiServer device"""

    gVstart  = time.time()

    defname  = gd(sys._getframe().f_code.co_name)[0:-4]
    defname  = defname[0:10] + f" #{wslIndex} {DevType[0:10]}:"
    alldata  = {}                                                         # dict for return data
    datalist = []
    response = ""
    rmsg     = ""

    while True: ########################################################### to allow break statements
    ### Tasmota plug devices
        if DevCat == "Tasmota" and DevType == "ENERGY":
            # {
            # "Time": "2026-01-02T10:27:59",
            # "ENERGY": {
            #     "TotalStartTime": "2025-11-12T08:56:02",
            #     "Total": 0.757,
            #     "Yesterday": 0.013,
            #     "Today": 0.006,
            #     "Power": 1.2,
            #     "ApparentPower": 8.982,
            #     "ReactivePower": 8.9,
            #     "Factor": 0.13,
            #     "Voltage": 230.3,
            #     "Current": 0.039
            # }
            # }

            volt, curr, powr, e_total, app_powr, rct_powr, factor, rdur1, rdur2 = (g.NAN,) * 8

            success, rmsg, statusSNS = getTasmotaData(url, DevType)
            if success:
                ### get values
                try:
                    Eresponse = statusSNS["ENERGY"]
                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")
                else:
                    try:
                        volt        = Eresponse["Voltage"]
                        curr        = Eresponse["Current"]
                        powr        = Eresponse["Power"]
                        e_total     = Eresponse["Total"]
                        app_powr    = Eresponse["ApparentPower"]
                        rct_powr    = Eresponse["ReactivePower"]
                        factor      = Eresponse["Factor"]           # is always same as: powr / app_powr
                    except Exception as e:
                        exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")

                datalist = [volt, curr, powr, e_total, app_powr, rct_powr, factor, rdur1, rdur2]


    ### Tasmota Geiger devices (mit Berry programmiert)
        elif DevCat == "Tasmota" and DevType == "GEIGER":
            # {
            # "GEIGER": {
            #     "CPM": 15,
            #     "CPS": 0,
            #     "LoopDur": 999999,
            #     "BurnTime": 249974,
            #     "HistSaveDur": null,
            #     "EveryDur": 381660,
            #     "CPM1": 22,
            #     "CPS1": 31,
            #     "ADC1": 3.61105
            #     "ADC2": 3.11111
            # }
            # }

            success, rmsg, statusSNS = getGeigerResponse(url, DevType)
            if success:
                ### get values
                try:
                    tmp         = statusSNS
                    strtmp      = str(tmp)
                    datalist    = []
                    options     = ("CPM", "CPS", "LoopDur", "BurnTime", "HistSaveDur", "EveryDur", "CPM1", "CPS1", "A0", "A1", "A2", "A3" )
                    ###             0      1      2          3           4              5           6       7       8       9       1ß      11
                    ### BurnTime:     Delta µs zu ??? ms
                    ### HistSaveDur:  Duration µs of saving one Hist record
                    ### Analog Volt:  per internal ADC or I2C chip

                    if not (strtmp.startswith("is Off") or strtmp.startswith("no fresh data")):
                        for opt in options:
                            tmpv    = tmp[opt]
                            optvals = g.NAN if tmpv is None else tmpv
                            datalist.append(optvals)

                        # datalist[0] = CPM (integer)
                        # datalist[1] = CPS (integer)
                        datalist[2] = round(0.001 * datalist[2], 3)   # LoopDur       --> ms
                        datalist[3] = round(0.001 * datalist[3], 3)   # LoopBurntime  --> ms
                        datalist[4] = round(0.001 * datalist[4], 3)   # HistSaveDur   --> ms
                        datalist[5] = round(0.001 * datalist[5], 3)   # EveryDur      --> ms
                        # datalist[6]  = CPM (integer)
                        # datalist[7]  = CPS (integer)
                        # datalist[8]  = A0(float)
                        # datalist[9]  = A1(float)
                        # datalist[10] = A2(float)
                        # datalist[11] = A3(float)

                    # iydprint(defname, f" datalist: {datalist}")
                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")


    ### Tasmota LM75AD devices (NATIVE driver)
        elif DevCat == "Tasmota" and DevType == "LM75AD":
            # "StatusSNS": {
            #     "LM75AD": {
            #         "Temperature": 20.8
            #     },
            #     "TempUnit": "C"
            # },
            Temp  = g.NAN
            Tunit = "FAIL"

            success, rmsg, statusSNS = getTasmotaData(url, DevType)
            if success:
                ### get values
                try:
                    Temp  = statusSNS["LM75AD"]["Temperature"]          # Temp
                    Tunit = statusSNS["TempUnit"]                       # "C"
                    if Temp  is None:
                       msg = f"{DevType} Temp is None"
                       writeTasmotaLog(f"{defname}{msg}")
                       Temp  = g.NAN

                    if Tunit is None: Tunit = "No Unit"

                    if Temp == 0.0:
                        msg = f"{DevType} Temp: {Temp}"
                        iydprint(defname, msg)
                        QueuefPrint(stime(), msg)
                        QueueSound("alarm")
                        writeTasmotaLog(f"{defname}{msg}")
                        Temp = g.NAN

                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")

            datalist = [Temp, Tunit]


    ### Tasmota BER_LM75B devices (mit Berry programmiert)
        elif DevCat == "Tasmota" and DevType == "BER_LM75B":
            # "StatusSNS": {
            #     "BER_LM75B": {
            #       "Temp": 22.75
            #     },
            # },
            Temp  = g.NAN

            success, rmsg, statusSNS = getTasmotaData(url, DevType)
            # iydprint(defname, f"BER_LM75B  statusSNS: {statusSNS}")
            if success:
                ### get values
                try:
                    Temp  = statusSNS["BER_LM75B"]["Temperature"]
                    if Temp is None:
                        msg = f"{DevType} Temp is None"
                        writeTasmotaLog(f"{defname}{msg}")
                        Temp  = g.NAN

                    if Temp == 0:
                        msg = f"{DevType} Temp: {Temp}  is 0.0"
                        iydprint(defname, msg)
                        QueuefPrint(stime(), msg)
                        QueueSound("alarm")
                        writeTasmotaLog(f"{defname}{msg}")

                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")

            datalist = [Temp]


    ### Tasmota BME280 devices (NATIVE driver)
        elif DevCat == "Tasmota" and DevType == "BME280":
            #    "StatusSNS": {
            #         "BME280": {
            #             "Temperature": 21.3,
            #             "Humidity": 27.9,
            #             "DewPoint": 2.0,
            #             "Pressure": 1021.2
            #         },
            #         "PressureUnit": "hPa",
            #     },
            Temp, Press, Humid, Xtra, Punit = g.NAN, g.NAN, g.NAN, g.NAN, "No Unit"

            success, rmsg, statusSNS = getTasmotaData(url, DevType)
            if success:
                ### get values
                try:
                    Temp  = statusSNS["BME280"]["Temperature"]          # Temp
                    Press = statusSNS["BME280"]["Pressure"]             # Press
                    Humid = statusSNS["BME280"]["Humidity"]             # Humid
                    Xtra  = statusSNS["BME280"]["DewPoint"]             # Xtra
                    Punit = statusSNS["PressureUnit"]                   # "hPa"

                    if Temp  is None: Temp  = g.NAN
                    if Press is None: Press = g.NAN
                    if Humid is None: Humid = g.NAN
                    if Xtra  is None: Xtra  = g.NAN
                    if Punit is None: Punit = "No Unit"

                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")

            datalist = [Temp, Press, Humid, Xtra, Punit]


    ### Tasmota BH1750 devices (NATIVE driver)
        elif DevCat == "Tasmota" and DevType == "BH1750":
            # "StatusSNS": {
            #     "BH1750": {
            #         "Illuminance": 530        (NOTE: unit: Lux (lx))
            #     },
            # },
            illum = g.NAN

            success, rmsg, statusSNS = getTasmotaData(url, DevType)
            if success:
                ### get values
                try:
                    illum = statusSNS["BH1750"]["Illuminance"]          # Light Units: Lux (lx)
                    if illum is None: illum = g.NAN
                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")
                    illum  = g.NAN

            datalist = [illum]


    ### Tasmota BER_BH1750 devices  (mit Berry programmiert)
        elif DevCat == "Tasmota" and DevType == "BER_BH1750":
            # "StatusSNS": {
            #   "BER_BH1750": {
            #         "Illuminance": 626.667    # (NOTE: unit: Lux (lx))
            #   },
            # },

            illum = g.NAN

            success, rmsg, statusSNS = getTasmotaData(url, DevType)
            # iydprint(defname, f"{DevType}  statusSNS: {statusSNS}")
            if success:
                ### get values
                try:
                    illum = statusSNS["BER_BH1750"]["Illuminance"]          # Light Units: Lux (lx)
                    if illum is None: illum = g.NAN
                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")
                    illum = g.NAN

            datalist = [illum]


    ### Tasmota GDK101 devices (NATIVE driver)
        elif DevCat == "Tasmota" and DevType == "GDK101":
            # "GDK101": {
            #     "Firmware": 1.6,
            #     "RadiationAvg10Min": 0.02,
            #     "RadiationAvg1Min": 0.05,
            #     "Status": 2,
            #     "Vibration": 0,
            #     "Measurement": "00:05"
            # }

            r1min, r10min, status, vibration, measurement, firmware = g.NAN, g.NAN, "none", 0, "none", "none"

            success, rmsg, statusSNS = getTasmotaData(url, DevType)
            if success:
                ### get values
                try:
                    iydprint(defname, "\n", json.dumps(statusSNS, indent=3))
                    if "GDK101" in statusSNS:
                        tmp         = statusSNS["GDK101"]
                        r1min       = tmp["RadiationAvg1Min"]
                        r10min      = tmp["RadiationAvg10Min"]
                        status      = tmp["Status"]
                        vibration   = tmp["Vibration"]
                        measurement = tmp["Measurement"]
                        firmware    = tmp["Firmware"]
                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")

            datalist = [r1min, r10min, status, vibration, measurement, firmware]


    ### Tasmota BER_GDK101 devices  (mit Berry programmiert)
        elif DevCat == "Tasmota" and DevType == "BER_GDK101":
            # {
            # "Rad1m": 1.8,
            # "CPM1m": 22,
            # "Rad10m": 2.38,
            # "CPM10m": 29,
            # "Status": 2,
            # "Vibration": 0,
            # "MeasTime": 10.46,
            # "Firmware": 0.6
            # }

            cpm1m, cpm10m, rad1m, rad10m, status, vibration, mtime, fw = (g.NAN,) * 8

            success, rmsg, statusSNS = getTasmotaData(url, DevType)
            if success:
                ### get values
                try:
                    # iydprint(defname, "\n", json.dumps(statusSNS, indent=3))
                    if "BER_GDK101" in statusSNS:
                        tmp = statusSNS["BER_GDK101"]
                        # icdprint(defname, "\n", json.dumps(tmp, indent=3))
                        rad1m     = tmp["Rad1m"]
                        rad10m    = tmp["Rad10m"]
                        cpm1m     = tmp["CPM1m"]
                        cpm10m    = tmp["CPM10m"]
                        status    = tmp["Status"]
                        vibration = tmp["Vibration"]
                        mtime     = tmp["MeasTime"]
                        fw        = tmp["Firmware"]
                        if rad1m        is None: rad1m      = g.NAN
                        if rad10m       is None: rad10m     = g.NAN
                        if cpm1m        is None: cpm1m      = g.NAN
                        if cpm10m       is None: cpm10m     = g.NAN
                        if status       is None: status     = g.NAN
                        if vibration    is None: vibration  = g.NAN
                        if mtime        is None: mtime      = g.NAN
                        if fw           is None: fw         = g.NAN

                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")

            # datalist = [rad1m, rad10m, status, vibration, mtime, fw]      # using µSv/h values
            datalist = [cpm1m, cpm10m, status, vibration, mtime, fw]        # using CPM values


    ### Tasmota BER_RADSENSE devices  (mit Berry programmiert)
        elif DevCat == "Tasmota" and DevType == "BER_RADSENSE":
            # {
            # "Counter": 22,
            # "Rad123": 636.4,
            # "Rad500": 637.4,
            # "ID": 125,
            # "Firmware": 32,
            # "Duration": 997,
            # "Sensitivity": 105
            # }

            success, rmsg, statusSNS = getRadSenseResponse(url, DevType)
            if success:
                ### get values
                try:
                    tmp         = statusSNS
                    datalist    = []
                    options     = ("Counter", "Rad123", "Rad500", "ID", "Firmware", "Duration", "Sensitivity")
                    temp        = tmp[options[5]]
                    temp        = g.NAN if temp is None else temp

                    if temp < 980 or temp > 1020:
                        datalist = [g.NAN] * 6
                    else:
                        for opt in options:
                            temp    = tmp[opt]
                            optvals = g.NAN if temp is None else temp
                            datalist.append(optvals)

                        datalist.append(datalist[0] * 3600 / datalist[6])

                    iydprint(defname, f" datalist: {datalist}")
                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  statusSNS: {statusSNS}")


    ### Simul Poisson devices - simulating Geiger counts from Poisson and Exponential Distribtion
        elif DevCat == "Simul" and DevType == "POISSON":
            ### duration is <1 ms

            response, rmsg, rdur1, rdur2 = "Dummy", "Dummy", g.NAN
            cpsraw      = 0
            deltat      = 0
            mean        = 100   # cps
            cycle       = 1.0   # logcycle length in sec
            success     = True

            ### this creates data from a Poisson distribution
            cps         = np.random.poisson(mean)
            g.WiFiServerList[wslIndex]["CPSlist"].append(int(cps))
            cpm = sum(g.WiFiServerList[wslIndex]["CPSlist"])

            ### this creates Poisson values from an exponential distribution of times between pulses
            while True:
                dtevent = np.random.exponential(1 / mean)     # duration before next pulse in sec
                deltat += dtevent
                if deltat < cycle: cpsraw += 1
                else:              break

            cps1st      = round(float(cpsraw / cycle), 0)
            ###         from PoissDistr  from ExpDistr
            datalist = [cpm, cps,        cps1st, round(float(cpsraw), 0), float(deltat), float(cycle) ]


    ### GLDS devices
        elif DevCat == "GLDS" and (DevType == "GMCserver"   or
                                   DevType == "SimulServer" or
                                   DevType == "PulseServer" or
                                   DevType == "RaspiServer"    ):
            response, rmsg, rdur1, rdur2 = getTasmotaResponse(url, "/data")
            if response > "":
                success = True
                try:
                    rlist = response.split(",")
                    for rl in rlist:
                        try:
                            if rl > ""  :   val = float(rl)
                            else:           val = g.NAN
                        except Exception as e:
                            exceptPrint(e, f"{DevType} data")
                            val = g.NAN
                        datalist.append(val)

                except Exception as e:
                    exceptPrint(e, defname + f"getting data {DevType}  response: {response}")
                    success = False
            else:
                success = False


    ### UNDEFINED - any other DevType
        else:
            response, rmsg, rdur1, rdur2 = "", f"DevType '{DevType}' is UNDEFINED", g.NAN, g.NAN
            success = False


    ### on success fill alldata with vname from varlist
        if success:
            try:
                for vindex, vname in enumerate(varlist):
                    # irdprint(defname, f"vindex: {vindex}  vname: {vname}")
                    if vindex > len(datalist) - 1: break                                       # datalist exhaustet
                    if vname in g.VarsCopy:        alldata.update({vname: datalist[vindex]})   # update alldata by vname
            except Exception as e:
                exceptPrint(e, f"Filling vars:  response: '{response}'  datalist: {datalist}")
        else:
            # FAILURE; no valid data
            g.LogReadingsFail += 1
            msg  = f"NO DATA from: '{DevType}' - datalist: {datalist}\n" + rmsg                 # need DevType for GUI mesg
            # if g.debug: QueuefPrint(longstime() + " " + msg, color="<red>", error=False)
            edprint(defname, msg)

    ### must have final break to exit while-loop
        break

    ### while-loop has ended ################################################################

    gVdurAfter = 1e3 * (time.time() - gVstart)  # is some <0.3 ms longer than the getTasmotaResponse call alone
    vprintLoggedValues(defname, varlist, alldata, gVdurAfter)

    return alldata


def getInfoWiFiServer(extended=False):
    """Info on the WiFiServer Device"""

    defname  = gd(sys._getframe().f_code.co_name)

    WiFiInfo           = "Configured Connection:        GeigerLog PlugIn\n"

    if not g.Devices["WiFiServer"][g.CONN]:
        # not connected
        WiFiInfo      += "<red>Device is not connected</red>"
    else:
        # is connected     N     url    CNCT  CAT   TYPE   Name   id     Vars
        wtmplt         = "#{:1s} {:26s} {:4s} {:9s} {:11s} {:23s} {:17s} {}\n"

        WiFiInfo      += "Connected Device:             {}\n".format(g.Devices["WiFiServer"][g.DNAME])
        WiFiInfo      += "\n"
        WiFiInfo      += wtmplt.format('N', "Activated Devices (URL)", "Cnct", "Category", "Type", "Name", "ID", "Variables")

        for i, wsl in enumerate(g.WiFiServerList):
            DevCat     = wsl["DevCat"] .strip()
            DevType    = wsl["DevType"].strip()
            vars       = wsl["DevVars"].strip()
            name       = wsl["DevName"].strip()
            id         = wsl["DevID"]  .strip()
            url        = geturl(i)
            connect    = "YES" if wsl["DevConnect"] else "NO"
            WiFiInfo  += wtmplt.format(str(i), url, connect, DevCat, DevType, name, id, vars)

        WiFiInfo      += "\n"
        WiFiInfo      += "Active Variables:             {}\n"        .format(g.WiFiServerVariables)
        WiFiInfo      += getTubeSensitivities(g.WiFiServerVariables)

    if extended:
        WiFiInfo      += "\n"
        WiFiInfo      += "Extended Info:\n"
        WiFiInfo      += "Activated Devices - by URL:\n"
        fail           = "FAIL"

        WiFiServerUsed = []
        for i, wsl in enumerate(g.WiFiServerList):
            if not wsl["DevConnect"]: continue

            DevCat     = wsl["DevCat"]
            DevType    = wsl["DevType"]
            DevUrl     = geturl(i)
            # iydprint(defname, f"{DevCat}  {DevType}  {DevUrl}")

            if wsl["DevConnect"]:
                ### all status details
                if not DevUrl in WiFiServerUsed:
                    response, rmsg, rdur1, rdur2 = getTasmotaResponse(DevUrl, "/cm?cmnd=status0")      # 'status0' gets everything
                    WiFiServerUsed.append(DevUrl)
                else:
                    continue

                if response > "":
                    try:
                        jresponse = json.loads(response)
                        if g.debug: iydprint(f"{defname} {DevUrl} Status0\n", json.dumps(jresponse, indent=3))      # pretty print
                        version   = jresponse["StatusFWR"]["Version"]                   # like: "StatusFWR": {"Version": "15.1.0(release-tasmota32)", ...
                        cpufreq   = jresponse["StatusFWR"]["CpuFrequency"]              # like: "StatusFWR": {"CpuFrequency": 160,
                        hardware  = jresponse["StatusFWR"]["Hardware"]                  # like: "StatusFWR": {"Hardware": "ESP32-D0WD-V3 v3.0"
                        progsize  = jresponse["StatusMEM"]["ProgramSize"] / 1e3         # like: "StatusMEM":{"ProgramSize":2082,"Free":797,
                        progfree  = jresponse["StatusMEM"]["Free"]        / 1e3         # like: "StatusMEM":{"ProgramSize":2082,"Free":797,
                        flashsize = jresponse["StatusMEM"]["FlashSize"]   / 1024        # like: "StatusMEM":FlashSize":16384,
                        TSleep    = jresponse["StatusSTS"]["Sleep"]                     # should be 1 [ms]

                    except Exception as e:
                        exceptPrint(e, defname + f"getting json")
                        version   = fail
                        cpufreq   = g.NAN
                        hardware  = fail
                        progsize  = g.NAN
                        progfree  = g.NAN
                else:
                    version   = fail
                    cpufreq   = g.NAN
                    hardware  = fail
                    progsize  = g.NAN
                    progfree  = g.NAN

                progmax     = progsize + progfree                                   # Est for total space available???
                pcprogfree  = progfree / progmax                                    # max prog size possible

                ### module info
                response, rmsg, rdur1, rdur2 = getTasmotaResponse(DevUrl, "/cm?cmnd=Module")
                if response > "":
                    try:
                        jresponse = json.loads(response)
                        # iydprint(defname, "\n", json.dumps(jresponse, indent=3))      # pretty print module info
                        TModule   = jresponse["Module"]
                    except Exception as e:
                        exceptPrint(e, defname + f"getting json on module")
                        TModule = fail
                else:
                    TModule = fail


                ### all Ufs (Universal File System) details
                response, rmsg, rdur1, rdur2 = getTasmotaResponse(DevUrl, "/cm?cmnd=Ufs")
                if response > "":
                    try:
                        jresponse = json.loads(response)
                        # iydprint(defname, "\n", json.dumps(jresponse, indent=3))      # pretty print Ufs
                        ufssize   = jresponse["Ufs"]["Size"] / 1e3                      # UfsSize 	Filesystem size in kb
                        ufsfree   = jresponse["Ufs"]["Free"] / 1e3                      # UfsFree 	Filesystem free size in kb
                        ufstype   = jresponse["Ufs"]["Type"]                            # UfsType 	Get filesystem type
                    except Exception as e:
                        exceptPrint(e, defname + f"getting json")
                        ufssize   = g.NAN
                        ufsfree   = g.NAN
                        ufstype   = 4
                else:
                    ufssize   = g.NAN
                    ufsfree   = g.NAN
                    ufstype   = 4

                prcfree   = ufsfree / ufssize                                            # % Ufsfree
                fstype    = ["None", "SD card", "Flash file", "LittleFS", fail][ufstype] # 0=none, 1=SD card, 2=Flash file, 3=LittleFS, 4=FAILURE
                HistSize  = getBerryHistSize(DevCat, DevType, DevUrl)

                WiFiInfo  += f"{DevUrl:29s} {'Tasmota Version'  :20s}: {version}\n"
                WiFiInfo  += f"{''    :29s} {'Tasmota Module'   :20s}: {TModule}\n"

                WiFiInfo  += f"{''    :29s} {'ESP32 Hardware'   :20s}: {hardware}\n"
                WiFiInfo  += f"{''    :29s} {'ESP32 Frequency'  :20s}: {cpufreq} MHz\n"
                WiFiInfo  += f"{''    :29s} {'ESP32 Flash Size' :20s}: {flashsize:0.3f} MiB\n"

                WiFiInfo  += f"{''    :29s} {'File System Size'   :20s}: {ufssize:0.3f} MB\n"
                WiFiInfo  += f"{''    :29s} {'File System Free'   :20s}: {ufsfree:0.3f} MB ({prcfree:0.1%})\n"
                WiFiInfo  += f"{''    :29s} {'File System Type'   :20s}: {fstype}\n"

                if  DevCat == "Tasmota" and DevType == "GEIGER":       # only for 'Tasmota Geiger Counter'
                    WiFiInfo  += f"{'' :29s} {'Current History' :20s}: {HistSize:<0,.0f} Bytes\n"

                WiFiInfo  += " \n"

    return WiFiInfo


#ping
def pingWiFiServer():
    """Ping the WiFiServer"""
    # NOTE: Remember that a host may choose to not respond to a ping (ICMP)
    #       request even if the host name is valid and the host exists!

    setBusyCursor()

    fprint(header("Pinging WiFiServer"))
    QtUpdate()
    WiFiServerUrls = []
    for i in range(len(g.WiFiServerList)):
        IP = g.WiFiServerList[i]["DevIP"]
        pr = f"#{i:<2d} Ping Result: IP:{IP:15s} "

        if IP in WiFiServerUrls:
            fprint(f"{pr} already pinged")

        else:
            WiFiServerUrls.append(IP)
            presult, ptime = ping(IP)
            if presult:
                fprint (f"<green>{pr} Success in {ptime}")
                bip()
            else:
                efprint(pr, "Failure - ", ptime)

    fprint(" ")

    setNormalCursor()


#hist
###
### History download #####################################################################################
###

### Download via WiFi
### ESP32 "classic" : (ESP32-D0WD-V3 v3.0)
###
#     ==== Get History from WiFiServer ======================================================
#     Database: /home/ullix/geigerlog/geigerlog/data/a1.hisdb
#     Selected WiFiServer: #1  : 10.0.0.108  Tasmota Geiger Counter
#     Downloaded 857,624 Bytes in 4.3 sec  (199.9 kBytes/sec)
#     Downloaded 857,427 Bytes in 4.3 sec  (200.4 kBytes/sec)
#     Downloaded 857,626 Bytes in 4.3 sec  (200.9 kBytes/sec)
#     Downloaded 860,706 Bytes in 4.3 sec  (200.5 kBytes/sec)
#     Downloaded 566,832 Bytes in 2.9 sec  (193.8 kBytes/sec)
#     Combo Download 4,000,219 Bytes in 2.9 sec  (199.2 kBytes/sec)
#     Extracting 46,740 records in 0.202 s  (230,994.7 rec/s)
#     Created DB of 46,740 records in 0.097 s  (481,008.6 rec/s)

### ESP32-C5: (ESP32-C5 v1.0)
###
#     ==== Get History from WiFiServer ======================================================
#     Database: /home/ullix/geigerlog/geigerlog/data/a1.hisdb
#     Selected WiFiServer: #0  : 10.0.0.45  Tasmota Geiger Counter
#     Downloaded 152,571 Bytes in 0.3 sec  (578.9 kBytes/sec)
#     Downloaded 152,558 Bytes in 0.3 sec  (572.6 kBytes/sec)
#     Downloaded 100,555 Bytes in 0.2 sec  (570.3 kBytes/sec)
#     Downloaded 152,568 Bytes in 0.3 sec  (565.0 kBytes/sec)
#     Downloaded 152,562 Bytes in 0.3 sec  (564.7 kBytes/sec)
#     Combo Download 710,818 Bytes in 0.3 sec  (564.5 kBytes/sec)
#     Extracting 3,774 records in 0.023 s  (161,048.6 rec/s)
#     Created DB of 3,774 records in 0.031 s  (119,929.0 rec/s)

### Extended Info:
#N Activated Devices (URL):
###  8 MB Flash system
#0 http://10.0.0.104:80       Tasmota Version     : 15.1.0(release-tasmota32)
#0                            ESP32 Hardware      : ESP32-D0WD-V3 v3.0
#0                            ESP32 Frequency     : 160 MHz
#0                            ESP32 Flash Size    : 8.000 MB (8,388,608 Bytes)
#0                            Flash Prog Size     : 2.082 MB (Max: 2.879 MB)
#0                            Flash Prog Free     : 0.797 MB (27.7%)
#0                            Flash Ufs Type      : LittleFS
#0                            Flash Ufs Size      : 4.416 MB
#0                            Flash Ufs Free      : 2.192 MB (49.6%)
#0                            Current History Size: 2,243,538 Bytes

###  4 MB Flash system
#0 http://10.0.0.102:80       Tasmota Version     : 15.1.0(release-tasmota32)
#0                            ESP32 Hardware      : ESP32-D0WD-V3 v3.0
#0                            ESP32 Frequency     : 160 MHz
#0                            ESP32 Flash Size    : 4.000 MB (4,194,304 Bytes)      !!! different
#0                            Flash Prog Size     : 2.082 MB (Max: 2.879 MB)
#0                            Flash Prog Free     : 0.797 MB (27.7%)
#0                            Flash Ufs Type      : LittleFS
#0                            Flash Ufs Size      : 0.320 MB                        !!! different
#0                            Flash Ufs Free      : 0.272 MB (85.0%)                !!! different
#0                            Current History Size: 25,367 Bytes

###  16 MB Flash system
#0 http://10.0.0.103:80       Tasmota Version     : 15.1.0(release-tasmota32)
#0                            ESP32 Hardware      : ESP32-D0WD-V3 v3.0
#0                            ESP32 Frequency     : 160 MHz
#0                            ESP32 Flash Size    : 16.000 MB (16,777,216 Bytes)    !!! different
#0                            Flash Prog Size     : 2.082 MB (Max: 2.879 MB)
#0                            Flash Prog Free     : 0.797 MB (27.7%)
#0                            Flash Ufs Type      : LittleFS
#0                            Flash Ufs Free      : 12.548 MB (99.5%)               !!! different
#0                            Current History Size: 36,893 Bytes


### Preise:
# https://de.aliexpress.com/item/1005005429891414.html?spm=a2g0o.productlist.main.9.6344H3doH3doqo&algo_pvid=8d3e577e-580a-46c8-b483-d451c6715ea0&algo_exp_id=8d3e577e-580a-46c8-b483-d451c6715ea0-8&pdp_ext_f=%7B%22order%22%3A%2218%22%2C%22eval%22%3A%221%22%2C%22fromPage%22%3A%22search%22%7D&pdp_npi=6%40dis%21EUR%212.39%211.79%21%21%212.74%212.05%21%40211b6a7a17655364832871417eefce%2112000033509756662%21sea%21DE%212579164188%21X%211%210%21n_tag%3A-29919%3Bd%3A4f864d32%3Bm03_new_user%3A-29895&curPageLogUid=ALmBfEofNjdE&utparam-url=scene%3Asearch%7Cquery_from%3A%7Cx_object_id%3A1005005429891414%7C_p_origin_prod%3A&gatewayAdapt=glo2deu
# ESP32-WROOM-32U 4 MB 8 MB 16 MB,  US $3.08, US $3.32, US $3.61, Versand US $3.77

#loadhist
def loadHistoryWiFiServer(sourceHist):
    """
    Download History from device (ONLY for Tasmota Geiger!) and create database
    return: error, message
    """
    ################################################################################
    def printResponse(response):
        counter = 0
        print("0000 : ", end="")
        for bb in response:
            counter += 1
            print(f"{bb:02X} ", end="")
            # print(f"{bb:03d} ", end="")
            if counter % 10 == 0 : print("  ", end="")
            if counter % 50 == 0 :
                print(f"\n{counter:04d} : ", end="")
        print()
    ################################################################################

    setNormalCursor()   # quiet cursor; has been set busy in ggeiger.py

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname, f" - sourceHist: '{sourceHist}'")
    setIndent(1)

    ### which WiFiServer?
    d = QInputDialog()
    d.setWindowIcon(g.iconGeigerLog)
    label = "Select WiFiServer to load History from\n"
    items = []
    for i, wsl in enumerate(g.WiFiServerList):
        if wsl["DevType"] == "GEIGER":
            items.append(f"#{i:<3d}: {wsl["DevIP"]}  {wsl["DevName"]}               ")

    selItem, ok = d.getItem(None, "Load History from WiFiServer", label, items, 0, editable=False)
    # iydprint(defname, f"selItem: {selItem}  ok: {ok}")
    if ok:
        msg = f"Selected WiFiServer: {selItem}"
        dprint(defname, msg)
        fprint(msg)
        QtUpdate()
    else:
        fprint("Loading History was canceled")
        setIndent(0)
        return 0, ""

    sndxl    = selItem.find("#")
    sndxr    = selItem.find(":")
    wslIndex = int(selItem[sndxl + 1 : sndxr])
    dprint(defname, f"wslIndex: {wslIndex}  ok: {ok}")

    DevCat  = g.WiFiServerList[wslIndex]["DevCat"]
    DevType = g.WiFiServerList[wslIndex]["DevType"]
    DevID   = g.WiFiServerList[wslIndex]["DevID"]
    DevUrl  = geturl(wslIndex)

    ### works only for  Tasmota Geiger devices
    if not (DevCat == "Tasmota" and DevType == "GEIGER"):
        msg = "A download can be made only from 'Tasmota Geiger' devices!"
        rdprint(defname, msg)
        QueuefPrint(msg, error=True)
        setIndent(0)
        return 0, ""

    ### download data from Tasmota on ESP32
    setBusyCursor()

    ### get HistFile Names as list
    response, rmsg, rdur1, rdur2 = getTasmotaResponse(DevUrl, f"/glhlist")
    iydprint(defname, "\n", json.dumps(json.loads(response), indent=3))          # pretty print
    if response == "":
        ### Failure
        msg = f"FAILURE: No HistFile List!  {DevCat} {DevType}:  response: \n{response[0:150]}   \nrmsg:{rmsg}"
        irdprint(defname, msg)
        setIndent(0)
        return 0, msg

    ### yes, HistFile data: ########################################################################
    # {
    # "HistFiles": {
    #     "Hist0": "1772379927.bin",
    #     "Hist1": "1772380915.bin",
    #     "Hist2": "1772381875.bin",
    #     "Hist3": "1772382832.bin",
    #     "Hist4": "1772383786.bin"
    # }
    # }


    ### mit C5: loadHistoryWiFiServer: File: '1772604509.bin': 16.043 kB in 0.3 s (kB/sec:  52.9  data: 605.6)

    ### mit C3: Full memory 16 MB:
    # ==== Get History from WiFiServer ======================================================
    # Database: /home/ullix/geigerlog/geigerlog/data/a1.hisdb
    # Selected WiFiServer: #0  : 10.0.0.116  Tasmota Geiger Counter
    # File: 1773436615.bin:1,814.193 kB  Full: 7944 ms 228 kB/s  Data: 7661 ms  237 kB/s  ovhd:  283 ms
    # File: 1773457475.bin:1,814.397 kB  Full: 8209 ms 221 kB/s  Data: 7619 ms  238 kB/s  ovhd:  590 ms
    # File: 1773478345.bin:1,814.330 kB  Full: 8228 ms 221 kB/s  Data: 7656 ms  237 kB/s  ovhd:  571 ms
    # File: 1773499230.bin:1,814.330 kB  Full: 8274 ms 219 kB/s  Data: 7689 ms  236 kB/s  ovhd:  585 ms
    # File: 1773520136.bin:1,814.236 kB  Full: 8044 ms 226 kB/s  Data: 7460 ms  243 kB/s  ovhd:  584 ms
    # File: 1773541061.bin:1,814.238 kB  Full: 7999 ms 227 kB/s  Data: 7411 ms  245 kB/s  ovhd:  587 ms
    # File: 1773561871.bin:  952.088 kB  Full: 4521 ms 211 kB/s  Data: 3933 ms  242 kB/s  ovhd:  588 ms
    # Created DB of 3,650,359 records in 3.199 s  (1,141,033.4 rec/s)
    #
    ### Average  Download:                    Overall: 222kB/s            Data: 240 kB/s

    try:
        cfg = json.loads(response)
        hfnames = list(cfg["HistFiles"].values())
        # iydprint(defname, f"hfnames: {hfnames}") # one-liner
    except Exception as e:
        exceptPrint(e, "json loading Hist Files")
        setIndent(0)
        return 0, ""

    responses = bytes(0)
    for hfname in hfnames:
        dstart  = time.time()
        response, rmsg, rdur1, rdur2 = getTasmotaResponse(DevUrl, f"/ufsd?download=/{hfname}", dtype="bytes")
        ddur    = 1e3 * (time.time() - dstart) # in ms

        responses += response

        size    = len(response)               # in Byte
        ovhd    = (ddur - rdur2)              # in ms
        msg     = f"File: {hfname}:{size / 1e3:9,.3f} kB  Full:{ddur:5.0f} ms{size/ddur:4.0f} kB/s  Data:{rdur2:5.0f} ms {size/rdur2:4.0f} kB/s  ovhd: {ovhd:4.0f} ms"
        cdprint(defname, msg)
        fprint(msg)
        QtUpdate()

    # iydprint(defname, f"type responses:  {type(responses)}  len(responses): {len(responses)}")
    # iydprint(defname, f"type response :  {type(response)}   len(response ): {len(response )}")

    ### getting data from bin files
    historyDB, historyDBcomments = extractBINRecords(responses)

    ### make DB
    updateWFSHistDB(historyDB, historyDBcomments, responses, DevCat, DevType, DevID)

    setNormalCursor()

    setIndent(0)
    return 0, ""


def extractBINRecords(response):
    """Get the data from the Hist downlaod of BIN files"""

    def lprint(*arg):
        return                  # to not print the details
        rdprint(*arg)

    start   = time.time()
    defname = gd(sys._getframe().f_code.co_name)

    g.WiFiServerHistDBcomments = []
    g.WiFiServerHistDB         = []
    CPMdeq                     = deque([g.NAN] * 60, 60)     # default deque list for 60 CPM values; fill with NAN

    RecCount  = 0
    linecount = 0
    index     = 0
    indexMax  = len(response)
    # rdprint(defname, f"indexMax: {indexMax}")

    TS, dTS, cpm, cps, temp, press, humid, dew, illum = (g.NAN,) * 9

    last_dTS = 0
    while True:
        if index >= indexMax:
            break

        r  = response[index]                    # <class 'int'>) from 1 Byte
        if r == 127:
            # Timestamp

            TS  = struct.unpack(">I", response[index + 1 : index + 5])[0]
            dTS = 0
            # last_dTS = -1
            last_dTS = 0
            lprint(defname,     f"index: {index:<5d}  r    : {r:3d}  TS: {TS}")
            index += 1 + 4
        else:
            if r >= 128:
                # r is "negative" (Bit 8 is set) --> Ambio

                dTS = r - 128
                ambio = response[index + 1 : index + 1 + 20]
                A = []
                for i in range(5):
                    ia = i * 4
                    value = round(struct.unpack(">f", ambio[ia : ia + 4])[0], 3)
                    A.append(value)

                lprint(defname, f"index: {index:<5d}  r-128: {r - 128:3d}  ambio: {A}")
                temp, press, humid, dew, illum = A
                index += 1 + 20

            else:
                # r is "positive" (< 128) --> Geiger
                dTS = r
                cps = struct.unpack(">H", response[index + 1 : index + 3])[0]
                CPMdeq.append(cps)
                lprint(defname, f"index: {index:<5d}  r    : {r:3d}  cps: {cps}")
                index += 1 + 2

        # gdprint(defname, f"dTS: {dTS}   last_dTS: {last_dTS}")

        if dTS > last_dTS:
            cpm = sum(CPMdeq)
            RecCount += 1
            makeDBRecord(RecCount, TS, last_dTS, cpm, cps, temp, press, humid, dew, illum)
            last_dTS = dTS
            dTS, cpm, cps, temp, press, humid, dew, illum = (g.NAN,) * 8
        else:
            continue

        ### Printing of record lines    # 0 = NO printing
        if 10:
            ### limited printing
            printlim = 5
            if  (linecount < printlim) or ((indexMax - index) < 6 * linecount) :
                linecount += 1
                iydprint(defname, f"HistRecord: {g.WiFiServerHistDB[-1]}")
            elif linecount == printlim:
                iydprint("<lines skipped>")
                linecount += 1
        else:
            ### print all
            iydprint(defname, f"HistRecord: {g.WiFiServerHistDB[-1]}")

    return g.WiFiServerHistDB, g.WiFiServerHistDBcomments


def makeDBRecord(RecCount, TS, dTS, cpm, cps, temp, press, humid, dew, illum):
    ### append to DB record

    g.WiFiServerHistDB.append(
        [
        RecCount,
        num2datestr(int(TS + dTS)),     # DateTime str
        cpm,                            # CPM:  counts per min
        cps,                            # CPS:  counts per sec
        None,
        None,
        None,
        None,
        None,
        illum,                          # actually belongs to Ambio values, but they are used up

        temp,                           # Temperature -> Temp
        press,                          # Pressure    -> Press
        humid,                          # Humidity    -> Humid
        dew,                            # Dew point   -> Xtra
        ]
    )


def updateWFSHistDB(historyDB, historyDBcomments, responses, DevCat, DevType, DevID):
    """Update the Hist DB with Hist Data"""

    start = time.time()
    defname = gd(sys._getframe().f_code.co_name)

    ### updating database - SQL Data
    gsup_sql.DB_insertData(g.hisConn, historyDB)

    ### updating database - SQL Device
    gsup_sql.DB_insertDevice(g.hisConn, stime(), f"{DevCat} {DevType} {DevID}")

    ### updating database - SQL Comments
    gsup_sql.DB_insertComments(g.hisConn, [
                                            ["HEADER",  None, "File created by reading history from device"],
                                            ["ORIGIN",  None, "Download from device"],
                                            ["DEVICE",  None, f"{DevCat} {DevType} {DevID}"],
                                            ["COMMENT", None, "Values: CPM, CPS"],
                                          ])

    ### updating database - SQL Comments
    gsup_sql.DB_insertComments(g.hisConn, historyDBcomments)

    ### updating database - SQL Bin (saving text file as blob)
    # gsup_sql.DB_insertBin (g.hisConn, str(responses))

    # multresp = bytes(0)
    # icdprint(defname, f"multresp: {multresp[0:99]}    type: {type(multresp)}")
    # for resp in responses:
    #     multresp += resp
    # iydprint(defname, f"multresp: {multresp[0:99]}    type: {type(multresp)}")
    # # gsup_sql.DB_insertBin (g.hisConn, responses)
    # gsup_sql.DB_insertBin (g.hisConn, multresp)
    gsup_sql.DB_insertBin (g.hisConn, responses)

    lenhist  = len(historyDB)                   # no of records
    duration = time.time() - start              # Dur in sec
    recRate  = lenhist   / duration             # records / sec
    msg      = f"Created DB of {lenhist:,d} records in {duration:0.3f} s  ({recRate:0,.1f} rec/s)"
    dprint(defname, msg)
    fprint(msg)


def showHistDetails():
    """Print filename and filesize in Bytes"""

    defname = gd(sys._getframe().f_code.co_name)

    msg = "Show History Details"
    QueuefPrint(header(msg))

    if g.hisConn is None:
        msg = f"A History database is not loaded"
        QueuefPrint(msg, error=True)
        return

    response = gsup_sql.DB_readBinblob(g.hisConn)
    filename = os.path.join(getPathToDataDir(), g.hisDBPath)
    if response is None: return

    bytecount = len(response)
    msg = f"Filename: {filename}"
    QueuefPrint(msg)
    dprint(defname, msg)
    msg = f"Total Byte Count: {bytecount:<8,d} Bytes"
    QueuefPrint(msg)
    dprint(defname, msg)


def saveHistoryDataAsCSV():
    """Save the History data as they are read from the db blob into a CSV file"""

    def lprint(*arg):
        return                  # to not print the details
        rdprint(*arg)

    defname = gd(sys._getframe().f_code.co_name)

    msg = "Save History Data to CSV"
    QueuefPrint(header(msg))

    if g.hisConn is None:
        msg = f"A History database is not loaded"
        QueuefPrint(msg, error=True)
        return

    response = gsup_sql.DB_readBinblob(g.hisConn)
    iydprint(defname, f"No of bytes: {len(response)}")

    # RecCount = 0
    RecCount = -1
    CPMdeq   = deque([g.NAN] * 60, 60)     # default deque list for 60 CPM values; fill with NAN

    filename = os.path.join(getPathToDataDir(), g.hisDBPath + ".csv")
    with open(filename, "wt", encoding="UTF-8", errors='replace', buffering = 1) as f:
        writeline = "Index, DateTime,               cpm,  cps,     temp,    press,    humid,      dew,    illum\n"
        f.write(writeline)

        index    = 0
        indexMax = len(response)

        TS, dTS, cpm, cps, temp, press, humid, dew, illum = (g.NAN,) * 9
        last_dTS = -1
        while True:
            if index >= indexMax:
                break

            r  = response[index]                      # r: not '<class 'int'>)'  when read from DB, but class str!

            if r == 127:
                # Timestamp

                TS  = struct.unpack(">I", response[index + 1 : index + 5])[0]
                dTS = 0
                last_dTS = -1
                lprint(defname,     f"index: {index:<5d}  r    : {r:3d}  TS: {TS}")
                index += 1 + 4
            else:
                if r >= 128:
                    # r is "negative" (Bit 8 is set) --> Ambio data

                    dTS = r - 128
                    ambio = response[index + 1 : index + 1 + 20]
                    A = []
                    for i in range(5):
                        ia = i * 4
                        value = round(struct.unpack(">f", ambio[ia : ia + 4])[0], 3)
                        A.append(value)

                    lprint(defname, f"index: {index:<5d}  r-128: {r - 128:3d}  ambio: {A}")
                    temp, press, humid, dew, illum = A
                    index += 1 + 20

                else:
                    # r is "positive" (< 128) --> Geiger data

                    dTS = r
                    cps = struct.unpack(">H", response[index + 1 : index + 3])[0]
                    CPMdeq.append(cps)
                    lprint(defname, f"index: {index:<5d}  r    : {r:3d}  cps: {cps}")
                    index += 1 + 2

            if dTS > last_dTS:
                cpm = sum(CPMdeq)
                # DT  = num2datestr(int(TS + dTS))
                DT  = num2datestr(int(TS + last_dTS))
                RecCount += 1
                # print(RecCount, TS, dTS, cpm, cps, temp, press, humid, dew, illum)
                last_dTS = dTS

                if not (np.isnan(cps)    and \
                        np.isnan(temp)   and \
                        np.isnan(press)  and \
                        np.isnan(humid)  and \
                        np.isnan(dew)    and \
                        np.isnan(illum)) :

                    writeline = f"{RecCount:5d}, {DT},{cpm:7.0f},{cps:5.0f},{temp:9.3f},{press:9.3f},{humid:9.3f},{dew:9.3f},{illum:9.3f}\n"
                    f.write(writeline)

                dTS, cpm, cps, temp, press, humid, dew, illum = (g.NAN,) * 8
            else:
                continue


def saveHistoryDataAsBIN():
    """Save the History data as they are read from the db blob into a '.bin' file"""

    defname = gd(sys._getframe().f_code.co_name)

    msg = "Save History Data to BIN file"
    QueuefPrint(header(msg))

    if g.hisConn is None:
        msg = f"A History database is not loaded"
        QueuefPrint(msg, error=True)
        return

    response = gsup_sql.DB_readBinblob(g.hisConn)

    try:
        filename = os.path.join(getPathToDataDir(), g.hisDBPath + ".bin")
        with open(filename, "wb") as f:
            f.write(response)

        msg = f"BIN file: {filename}"
        dprint(defname, msg)
        QueuefPrint(msg)
    except Exception as e:
        exceptPrint(e, "writing local History file as BIN")


def showHistData(Flag=""):
    """Print data as text"""

    defname = gd(sys._getframe().f_code.co_name)

    msg = "Show History Data"
    if Flag > "" : msg += " Excerpt"
    QueuefPrint(header(msg))

    if g.hisConn is None:
        msg = f"A History database is not loaded"
        QueuefPrint(msg, error=True)
        return

    QueuefPrint(f"Database: {g.hisDBPath}")

    response = gsup_sql.DB_readBinblob(g.hisConn)
    if response is None:
        QueuefPrint(f"Database: has no (raw) History data!", error=True)
        return

    try:
        if Flag == "" :
            srec = f"#{0:<6d} "
            for i, rec in enumerate(response):
                if i % 20 == 0 and i > 0 :
                    QueuefPrint(srec)
                    srec = f"#{i:<6d} "
                elif i % 10 == 0 and i > 0: srec += "  "
                srec += f"{rec:02X} "
        else:
            size    = len(response)
            sizetop = size % 20
            plimit  = 100
            srec    = f"#{0:<6d} "

            for i, rec in enumerate(response):
                if   i <= plimit or i > size - plimit - sizetop -1:
                    if i % 20 == 0 and i > 0 :
                        QueuefPrint(srec)
                        srec = f"#{i:<6d} "
                    elif i % 10 == 0 and i > 0: srec += "  "
                    srec += f"{rec:02X} "

                elif i == plimit + 1:
                    srec = "..."

    except Exception as e:
        exceptPrint(e, defname)

### end History download stuff ###################################################################


def resetWiFiDevices(select=None):
    """Reset all WiFiServer Devices - but only when connected"""

    rstart = time.time()

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    selector = "Selected" if select == "select" else "All"
    fprint(header(f"Resetting {selector} WiFiServer Devices (if connected)"))
    QtUpdate()

    if select is not None:
        d = QInputDialog()
        d.setWindowIcon(g.iconGeigerLog)
        label = "Select WiFiServer to Reset"
        items = []
        for i, wsl in enumerate(g.WiFiServerList):
            items.append(f"#{i:<3d}: {wsl["DevIP"]}  {wsl["DevName"]}")
        selItem, ok = d.getItem(None, "Reset Selected WiFiServer Device", label, items, 0, editable=False)
        # iydprint(defname, f"selItem: {selItem}  ok: {ok}")
        if ok:
            sndxl     = selItem.find("#")
            sndxr     = selItem.find(":")
            selIndex = int(selItem[sndxl + 1 : sndxr])
            # iydprint(defname, f"selIndex: {selIndex}  ok: {ok}")
        else:
            fprint("Resetting was canceled")
            setIndent(0)
            return

    setBusyCursor()

    for wslIndex, wsl in enumerate(g.WiFiServerList):
        if select is not None:                            # on not None do only a single server
            if wslIndex != selIndex:  continue

        if not g.WiFiServerList[wslIndex]["DevConnect"]:  continue          # must be connected for resetting!

        DevCat  = g.WiFiServerList[wslIndex]["DevCat"]
        DevType = g.WiFiServerList[wslIndex]["DevType"]
        DevUrl  = geturl(wslIndex)
        msg     = f"Resetting WiFiServer #{wslIndex}  {DevCat}  {DevType}  @ url: {DevUrl}"
        fprint(msg)

        if DevCat == "Tasmota" and DevType == "GEIGER":
            msg = eraseTasmotaHist(DevCat, DevType, DevUrl)
            dprint(defname, f"msg: {msg}")
        else:
            if   DevCat == "GLDS":    command = "/reset"                     # maybe a dummy reset
            elif DevCat == "Tasmota": command = ""                           # maybe a dummy reset
            else:                     command = "/reset"                     # all new devices should have it

            if command > "":
                response, rmsg, rdur1, rdur2 = getTasmotaResponse(DevUrl, command)
                if response == "":  msg = "FAILURE"
                else:               msg = "Success"
            else:
                msg = "Device has no Reset Option"

        fprint(msg)

    rdur = 1000 *(time.time() - rstart)
    dprint(defname, f"Dur: {rdur:0.1f} ms")

    setNormalCursor()

    setIndent(0)


def eraseTasmotaHist(DevCat, DevType, url):
    """Send History Delete Command to Tasmota Geiger"""

    BHstart = time.time()
    defname = gd(sys._getframe().f_code.co_name)

    if not(DevCat == "Tasmota" and DevType == "GEIGER"):  return "No Action"

    ### get response like: RESULT = {"Erase Hist": {"Action" : "Done", "TotalSize": 3433603}}
    response, rmsg, rdur1, rdur2 = getTasmotaResponse(url, f"/cm?cmnd=glerase")
    iydprint(defname, f"response: {response}")

    if response == "":
        msg = "FAILURE"
    else:
        msg = "Success"
        try:
            jresponse   = json.loads(response)
            iydprint(defname, "\n", json.dumps(jresponse, indent=3))          # pretty print
        except Exception as e:
            exceptPrint(e, f"{DevCat} {DevType} bad response: '{response}")

        BHdur = 1e3 * (time.time() - BHstart)
        msg  += f" - Deleted History in {BHdur:0.0f} ms"

    return msg


def getBerryHistSize(DevCat, DevType, url):
    """Get History Size from Tasmota"""

    BHstart = time.time()
    defname = gd(sys._getframe().f_code.co_name)

    HistSize = g.NAN

    if DevCat == "Tasmota" and DevType == "GEIGER":   # only for Tasmota Geiger Counter

        ### getBerryHistSize:   response: {"HistSize": {"TotalSize": 2879241}}
        response, rmsg, rdur1, rdur2 = getTasmotaResponse(url, f"/cm?cmnd=glhsize")
        iydprint(defname, f"response: {response}")
        if response > "":
            msg = "Success"
            try:
                jresponse   = json.loads(response)
                # iydprint(defname, "\n", json.dumps(jresponse, indent=3))          # pretty print
                HistSize   = jresponse["HistSize"]["TotalSize"]                   #
            except Exception as e:
                exceptPrint(e, f"{DevCat} {DevType} bad response: '{response}")

            BHdur = 1e3 * (time.time() - BHstart)
            msg  += f" - Found History of {HistSize:,d} Bytes in {BHdur:0.0f} ms"
            cdprint(defname, msg)

    return HistSize

