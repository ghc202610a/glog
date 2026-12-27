#! /usr/bin/env python
# -*- coding: utf-8 -*-

"""
gdev_radpro.py - GeigerLog module to handle devices with the RadPro firmware.
                 see: https://github.com/Gissio/radpro
"""

### Marke: torchbearer
### spectrometer: python3 -m tobes_ui.main /dev/ttyUSB1 -e auto -o
### download from: https://github.com/wejn/tobes-ui
### article: https://hackaday.com/2025/03/31/software-hacks-unlock-cheap-spectrometer/

### Serial Terminal
### python -m serial.tools.miniterm -h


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

### RadPro Devices:
#
# Dev#1:  Yellow FNIRSI GC-01:
# Chip:   CH32F103
#         R8T6
#         401546C10
#         WCH
# Tube:   J321     2022  12
# Batt:   JHCY703048  3.7V   1100 mAh   4.07 Wh   22/12
# Voltage Test:
#         Setting to 56.07kHz, 50% --> Voltage = 231 V
# Messung Logiksignal PWM:
#         Ich hab das PWM Signal an Widerstand R9 (an dessen Tube-Seite) gefunden. Oszi sagt ok
# Schaltung:
#         https://github.com/Gissio/radpro/blob/main/docs/devices/FNIRSI%20GC-01/schematics.pdf
#
# Tube as desklamp; lightning, fireworks
# https://www.youtube.com/watch?v=avdHJTEzvmQ
#
# neue Messung 2024-11-06:
#   A-Volt: setting by GeigerLog: 400V
#   A-Volt: 323 Volt (via 1GOhm and OW18E#1)
#   PWM-F:  169.03 Hz
#   Duty:   50%
#
#-----------------------------------------------------------------------------------------------
# Dev#2:  Blue FNIRSI GC-01:
# Chip:   Geehy
#         APM32
#         F103RBT6
#         NTRN7      D1
#         3141     2306
#                   arm
# Tube:   J321     2024 1
# Batt:   JHCY 703048  3.7V   1100 mAh   4.07 Wh  23/11
# A-Volt: 689 V (Factory default)
# Messung Logiksignal PWM:
#     same position as with yellow device
# PWM F:  56.07 kHz
#     D:  50.0 %
#
# neue Messung 2024-11-06:
#   A-Volt: 489 Volt (via 1GOhm and OW18E#1)
#   PWM-F:  56.2 kHz
#   Duty:   50%
#
# NOTE: user Alf has:  FNIRSI GC-01 (APM32 F103CB)
#       he also has:   Bosean FS-5000
#       both on RadPro 2.0.2
#-----------------------------------------------------------------------------------------------
#
# Dev#3:  Yellow FNIRSI GC-01: Deutlich anderer Aufbau!
# Chip:   ???? Beschriftung von IC1 ist entfernt
#
# Tube:   j613
# Batt:   Rundzelle, keine Beschriftung
# A-Volt: 456V  (Factory Default)
# Messung Logiksignal PWM:
# PWM:    An R22 unsauberes Signal von 2.0kHz, Duty: 20.0%
# USB:    Only for Charging? Are Data-Pins even connected?
#-----------------------------------------------------------------------------------------------
#
# Dec#4:  GMC-800 mit RadPro 3.1.1
#         kein eigenes Gerät; Daten von Michel2017
#         see: https://sourceforge.net/p/geigerlog/tickets/14/
# GeigeLog version 2.2pre06 on MAC
# 04 16:16:04.764 ...245       initRadPro:
# 04 16:16:04.764 ...246          getPortList: (without symlinks)
# 04 16:16:04.766 ...247             Port: /dev/cu.Bluetooth-Incoming-Port - n/a               Manufacturer: None               Description: n/a
# 04 16:16:04.766 ...248             Port: /dev/cu.TAPA1100E-A2BCD - n/a                       Manufacturer: None               Description: n/a
# 04 16:16:04.766 ...249             Port: /dev/cu.debug-console - n/a                         Manufacturer: None               Description: n/a
# 04 16:16:04.766 ...250             Port: /dev/cu.usbserial-210 - USB Serial


from gsup_utils import *
import gsup_sql
import gsup_tools

__author__      = "ullix"
__copyright__   = "Copyright 2024 - 2025"
__credits__     = ["Gissio"]            # original code
__license__     = "GPL3"


def initRadPro():
    """Find serial device by USB-manufactuerer and check it for being a RadPro device"""

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    ### Serial Port
    if g.RadProPort              == "auto":  g.RadProPort               = "auto"          # do not change
    if g.RadProBaud              == "auto":  g.RadProBaud               = 115200          #
    if g.RadProTimeoutR          == "auto":  g.RadProTimeoutR           = 0.5             # serial timeout for Read
    if g.RadProTimeoutW          == "auto":  g.RadProTimeoutW           = 0.5             # serial timeout for Write
    if g.RadProTimeoutRHist      == "auto":  g.RadProTimeoutRHist       = 10.0            # serial timeout for Read when reading Hist

    ### Some config
    if g.RadProVoltageDefault    == "auto":  g.RadProVoltageDefault     = 500
    if g.RadProHVControl         == "auto":  g.RadProHVControl          = [False, 100, 0.425]
    if g.RadProVoltageGeneration == "auto":  g.RadProVoltageGeneration  = "GLdefault"
    if g.RadProClockCorrection   == "auto":  g.RadProClockCorrection    = 30
    if g.RadProClockNextCorrMin  == "auto":  g.RadProClockNextCorrMin   = (getMinute() + g.RadProClockCorrection) % 60
    if g.RadProVariables         == "auto":  g.RadProVariables          = "CPM3rd, CPS3rd"

    if not findRadProDevice():
        # did NOT find a RadPro
        initresponse = "A RadPro device was not detected"
        g.RadProPort = "auto"           # prepare for trying again

    else:
        # DID find a RadPro
        initresponse = ""

        # mark device as connected and named 'RadPro'
        g.Devices["RadPro"][g.CONN]  = True
        g.Devices["RadPro"][g.DNAME] = "RadPro "   # not used anywhere

        # if g.RadProVoltageDefault    == "auto":  g.RadProVoltageDefault     = 500
        # if g.RadProHVControl         == "auto":  g.RadProHVControl          = [False, 100, 0.425]
        # if g.RadProVoltageGeneration == "auto":  g.RadProVoltageGeneration  = "GLdefault"
        # if g.RadProClockCorrection   == "auto":  g.RadProClockCorrection    = 30
        # if g.RadProClockNextCorrMin  == "auto":  g.RadProClockNextCorrMin   = (getMinute() + g.RadProClockCorrection) % 60
        # if g.RadProVariables         == "auto":  g.RadProVariables          = "CPM3rd, CPS3rd"

        g.RadProScanType = "Off"    # is Off by default anyway in gglobs.py

        ### determine all configured vars and set to NAN in local values holder
        g.RadProVariables = setLoggableVariables("RadPro", g.RadProVariables)
        for vname in g.Devices["RadPro"][g.VNAMES]: g.RadProValues[vname] = g.NAN

        ### determine the HV parameter
        g.RadProHVparameter = getRadProHVparameter()

        ### set the default Anode voltage
        if g.RadProVoltageDefault == "off":
            dprint(defname, f"NOT setting the Anode Voltage due to user configuration")
        else:
            dprint(defname, f"Set Anode Voltage to: {g.RadProVoltageDefault} V")
            setIndent(1)
            setRadProVoltage(g.RadProVoltageDefault)
            setIndent(0)

        ### record the clockdrift
        dprint(defname, f"Get clock drift:")
        setIndent(1)
        getClockDrift()
        setIndent(0)
        dprint(defname, f"Observed Clockdrift:   {g.RadProClockDrift:+0.0f} sec, from: {g.RadProClockDriftFrom}  {g.RadProClockDriftMsg}")

        dprint(defname, "RadProPort:            ", g.RadProPort)
        dprint(defname, "RadProVoltageDefault:  ", g.RadProVoltageDefault)
        dprint(defname, "RadProHVFormula:       ", g.RadProVoltageConfigStr)
        dprint(defname, "RadProHVControl:       ", g.RadProHVControl)
        dprint(defname, "RadProClockCorrection: ", g.RadProClockCorrection)
        dprint(defname, "RadProVariables:       ", g.RadProVariables)
        dprint(defname, "RadProScanType:        ", g.RadProScanType)

        ### do a clock correction by setting time of counter to that of computer, but only if so configured
        # gdprint(defname, f"g.RadProClockCorrection: {g.RadProClockCorrection}    g.RadProClockDrift: {g.RadProClockDrift}")
        if g.RadProClockCorrection > 0:
            if abs(g.RadProClockDrift) > 1:
                # gdprint(defname, f"Correcting clock drift:")
                setIndent(1)
                setRadProDateTime(verbose=True)
                setIndent(0)
                # g.RadProClockNextCorrMin = (getMinute() + g.RadProClockCorrection) % 60
            else:
                msg = f"No need for correcting clock drift:"
                # gdprint(defname, msg)
                # QueuefPrint(msg)

        ### init Threading
        g.RadProThreadRun     = True
        g.RadProThread        = threading.Thread(target=ThreadTargetRadPro, args=["Dummy"]) # auch tuple (args=("Dummy",)) möglich, aber NUR einzelnes Argument!
        g.RadProThread.daemon = True
        g.RadProThread.start()

    ### fill local RadPro Comments
    for vvname in g.RadProVariables.split(","):
        vname = vvname.strip()
        # iydprint(defname, f"vname: {vname}")
        if   "CPM"   in vname:  g.VarsCopy[vname][6] = "CPM"
        elif "CPS"   in vname:  g.VarsCopy[vname][6] = "CPS"
        elif "Temp"  in vname:  g.VarsCopy[vname][6] = "Freq Hz"
        elif "Press" in vname:  g.VarsCopy[vname][6] = "Duty %"
        elif "Humid" in vname:  g.VarsCopy[vname][6] = "Headstart ms"
        elif "Xtra"  in vname:  g.VarsCopy[vname][6] = "DataDur ms"
        # iydprint(defname, f"g.VarsCopy[vname]: {g.VarsCopy[vname]}")

    gsup_tools.displayLastValuesWindow()

    # dprint(defname, "Done")
    setIndent(0)
    return initresponse


def findRadProDevice():
    """
    Find a RadPro device by checking response to command  "GET deviceId" on every port
    return:         True when found, False otherwise
    data are in:    g.RadProHardwareId, g.RadProSoftwareId, g.RadProDeviceId
    """

    defname = gd(sys._getframe().f_code.co_name)

    foundDevice = False

    if (g.RadProPort == "auto"):

        ### detect OS
        sysOS = (sys.platform).upper()
        if   "WIN32"  in sysOS: myOS = 'windows'
        elif "LINUX"  in sysOS: myOS = 'linux'
        elif "DARWIN" in sysOS: myOS = 'mac'
        else:                   myOS = 'unknown'

        # check all USB ports and make list of all qualifying ones.
        myPortList     = getPortList(symlinks=False)
        parsedPortList = []
        for port in myPortList:
            ### redundant:
            # cdprint(defname, f"Port: {port}  Device: {port.device}   Manufacturer: {str(port.manufacturer):15s}  Description: {port.description:15s}  Product: {port.product}")

            if myOS == "linux":         ### Linux
                if port.product == "Rad Pro":
                    parsedPortList.append(port)

            elif myOS == "windows":     ### Windows
                ### Frustratingly, Windows overwrites both product and manufacturer :-((
                parsedPortList.append(port)     # cannot distinguish ports; make setup to test them all

            elif myOS == "mac":         ### MacOS
                if 0:
                    parsedPortList.append(port)     # cannot distinguish ports; make setup to test them all
                else:
                    if port.product == "USB Serial":
                        parsedPortList.append(port)

            else:                       ### all other OS (do like for Windows, mark all ports)
                parsedPortList.append(port)     # cannot distinguish ports; make setup to test them all

        ports = [port.device for port in parsedPortList]
        dprint(defname, "Port-Candidates for RadPro are: ", ports)

    else:
        ### use user defined port
        if os.path.exists(g.RadProPort):
            ports = [g.RadProPort]
            msg   = f"RadPro uses <b>user-configured</b> port: '{g.RadProPort}'"
            dprint(defname, msg)
            fprint(msg)
        else:
            msg   = f"<b>User-configured</b> port: '{g.RadProPort}' does NOT exist!"
            dprint(defname, msg)
            fprint(msg)
            return foundDevice

    # check ports for proper RadPro device response; (yielding Hardware, Software, Device -ID)
    # use first found qualifying port
    if len(ports) > 0:
        dprint(defname, f"Searching for RadPro Device on all Port-Candidates")
        for g.RadProPort in ports:
            # dprint(defname, f"Searching for RadPro Device on port: '{g.RadProPort}'")
            setIndent(1)
            dprint(defname, cleanupRadPro())
            dprint(defname, f"Query port '{g.RadProPort}' for device:")
            setIndent(1)
            qresp = queryRadPro("GET deviceId") # return like: FNIRSI GC-01 (CH32F103C8);Rad Pro 2.0.1beta3;88eb5698
            # mdprint(defname, f"qresp: '{qresp}    qresp.count(): {qresp.count(';')}")
            setIndent(0)
            if qresp > "" and qresp.count(";") == 2:                                        # need 3 items
                g.RadProHardwareId, g.RadProSoftwareId, g.RadProDeviceId = qresp.split(";")
                foundDevice = True
                msg = f"Found RadPro device: '{qresp}'  on port: {g.RadProPort}"
                gdprint(defname, msg)
                fprint(msg)

                break
            else:
                g.RadProHardwareId, g.RadProSoftwareId, g.RadProDeviceId = None, None, None
                dprint(defname, f"Did NOT find a device!")
            setIndent(0)
    else:
        rdprint(defname, f"Did NOT find a port!")

    return foundDevice


def ThreadTargetRadPro(args):
    """The thread to read the variables from the device"""

    fullstart = time.time()
    defname = gd(sys._getframe().f_code.co_name)
    # rdprint(defname, "args: ", args)

    varlist  = g.Devices["RadPro"][g.VNAMES]
    while g.RadProThreadRun:
        time.sleep(0.1)
        if not g.logging:
            # rdprint(defname, "not logging")
            needRecentHist = True
        else:
            # gdprint(defname, "logging")
            ### this gets the recent history to calc last 60 CPS
            if needRecentHist:
                cdprint(defname, "needRecentHist")
                # fill CPS-deque
                g.RadProLast60CPS = deque([], 60)                # default deque list with a single CPS=0
                lastMin           = 5                            # to get last minutes of records
                try:
                    Hist, _, _    = getHistRadPro(startTime = int(time.time() - (lastMin * 60))) # use only last X min
                    # iydprint(defname, f"Hist: len: {len(Hist)}  {Hist}")
                    if len(Hist) <= 2:
                        dprint(defname, f"No Hist data in the last {lastMin} min  g.RadProLast60CPS: {g.RadProLast60CPS}")
                    else:
                        sumHistCPS = 0
                        counter    = 0
                        for i, rec in enumerate(Hist[-lastMin * 60:]):
                            # rdprint(defname, "rec: ", rec)
                            if i == 0: continue
                            hTime       = rec[0]
                            hCPM        = rec[1]
                            sumHistCPS += hCPM
                            counter    += 1

                        avgCPM = sumHistCPS / counter
                        avgCPS = avgCPM / 60
                        # rdprint(defname, f"avgCPM: {avgCPM}   avgCPS: {avgCPS}")

                        if not np.isnan(avgCPS):
                            poissval = []
                            cdprint(defname, f"Making 60 CPS Poisson values averaging CPM={avgCPM:0.3f} --> CPS={avgCPS:0.3f}")
                            for p in np.random.poisson(avgCPS, 60):
                                poissval.append(int(p))                 # conversion from numpy 64bit to Python int()
                            g.RadProLast60CPS = deque(poissval, 60)     # deque list filled with CPS in all 60 places for CPS averaging avgCPS

                        dprint(defname, f"Got History for last {lastMin} min with {len(Hist)} records; last one from '{num2datestr(hTime)}', averaging CPM={avgCPM:0.3f} --> CPS={avgCPS:0.3f}")
                        # gdprint(defname, f"Creating fake 'last 60sec' record: {g.RadProLast60CPS}")

                except Exception as e:
                    exceptPrint(e, defname + "Getting Hist Data for CPS deque; continuing with empty deque")

                # rdprint(defname, f"Current 'last 60sec' CPS record: {g.RadProLast60CPS}")

                # nexttime = time.time()
                nexttime = g.nexttime - g.RadPro_DurAllCalls / 1e3
                needRecentHist = False


### this fetches the values
            if time.time() >= nexttime:
                THREAD_RadPro_fetchValues(varlist)      # fetch the values
                nexttime += 1                           # always use 1 sec cycle; everything else gives Non-Poisson CPS!
                # iydprint(defname, f"nexttime: {nexttime}   DateTime: {num2datestr(nexttime)}")

                # now scanning if needed
                updateScanRadPro()

### set some RadPro properties (at this place there cannot be a conflict for double-calling via Serial)
            ### clock correction
            if g.RadProClockCorrection > 0:
                nowminute = getMinute()     # beides ist class int
                # gdprint(defname, f"nowminute: {nowminute}  g.RadProClockNextCorrMin: {g.RadProClockNextCorrMin}    g.RadProClockDrift: {g.RadProClockDrift}")
                if nowminute == g.RadProClockNextCorrMin:
                    setRadProDateTime(verbose=True)
                    g.RadProClockNextCorrMin = (nowminute + g.RadProClockCorrection) % 60
                    # gdprint(defname, f"CurrentMinute: {getMinute()}  RadProClockNextCorrMin: {g.RadProClockNextCorrMin}" )
                # else:
                #     # mdprint(defname, f"no time for correction, nowminute: {nowminute}  nextcorr: {g.RadProClockNextCorrMin}")
                #     print(".", end="")

            ### printing RadPro info
            if g.RadProFlagInfo > 0:
                rdprint(defname, "printing radpro info")
                if g.RadProFlagInfo == 1: info = getInfoRadPro(extended=False)      # g.RadProFlagInfo == 1
                else:                     info = getInfoRadPro(extended=True)       # g.RadProFlagInfo == 2
                QueuefPrint(info)
                g.RadProFlagInfo = 0

            ### setting RadPro time (on user command)
            if g.RadProFlagDateTime:
                setRadProDateTime(verbose=True)
                g.RadProFlagDateTime = False


def updateScanRadPro():
    """Execute a Scan if so commanded"""

    defname = gd(sys._getframe().f_code.co_name)

    ### No Scan unless RadProVoltageDefault is not off!
    if g.RadProVoltageDefault == "off":
        # msg = "Cannot Scan as RadProVoltageDefault is set to 'off' in RadPro part of config!"
        # iydprint(defname, msg)
        # qefprint(msg)
        return

    if g.RadProScanType in ("Freq", "Duty", "Volt"):
        if (g.LogReadings % g.RadProScanUpdate) == 0:

        # Freq Scan
            if g.RadProScanType == "Freq":
                ## scan of freq @ fixed duty

                if g.RadProScanUp:  g.RadProFrequency *= g.RadProScanFstep
                else:               g.RadProFrequency /= g.RadProScanFstep

                # # sinewave change
                # g.RadProFrequency = 100 + 250 + (np.sin(g.LogReadings / 5) * 250)
                # ydprint(defname, f"g.RadProFrequency: {g.RadProFrequency:0.2f}")

                if g.RadProFrequency >= g.RadProScanFmax:
                    g.RadProScanFindex += 1
                    if g.RadProScanFindex >= len(g.RadProScanFselect):
                        g.STOPlogging = True
                        setRadProVoltage(g.RadProVoltageDefault)
                        g.RadProScanType = "Off"
                        return

                    g.RadProScanFindex  = g.RadProScanFindex % len(g.RadProScanFselect)
                    g.RadProScanFduty   = g.RadProScanFselect[g.RadProScanFindex]
                    g.RadProFrequency   = g.RadProScanFmin
                    g.RadProDutycycle   = g.RadProScanFduty
                    # ydprint(defname, "g.RadProScanFindex: ", g.RadProScanFindex)
                    # ydprint(defname, "g.RadProScanFduty:  ", g.RadProScanFduty)
                    # ydprint(defname, "g.RadProFrequency:  ", g.RadProFrequency)
                    # ydprint(defname, "g.RadProDutycycle:  ", g.RadProDutycycle)
                    msg = "Step Change"
                    ydprint(defname, msg)
                    QueuefPrint(f"{stime()}  " + msg)

                setRadProPWM()

                msg = f"Scanning: Freq: {getRadProFreq():6.6g} Hz   @Duty: {getRadProDuty():0.6g}%"

        # Duty Scan
            elif g.RadProScanType == "Duty":
                ## for scan of duty @ fixed freq

                if g.RadProScanUp:  g.RadProDutycycle += g.RadProScanDstep
                else:               g.RadProDutycycle -= g.RadProScanDstep

                if g.RadProDutycycle >= g.RadProScanDmax:
                    g.RadProScanDindex += 1
                    if g.RadProScanDindex >= len(g.RadProScanDselect):
                        g.STOPlogging = True
                        setRadProVoltage(g.RadProVoltageDefault)
                        g.RadProScanType = "Off"
                        return
                    g.RadProScanDindex  = g.RadProScanDindex % len(g.RadProScanDselect)
                    g.RadProScanDfreq   = g.RadProScanDselect[g.RadProScanDindex]
                    g.RadProDutycycle   = g.RadProScanDmin
                    g.RadProFrequency   = g.RadProScanDfreq
                    # ydprint(defname, "g.RadProScanDindex: ", g.RadProScanDindex)
                    # ydprint(defname, "g.RadProScanDfreq:  ", g.RadProScanDfreq)
                    # ydprint(defname, "g.RadProFrequency:  ", g.RadProFrequency)
                    # ydprint(defname, "g.RadProDutycycle:  ", g.RadProDutycycle)
                    msg = "Step Change"
                    ydprint(defname, msg)
                    QueuefPrint(f"{stime()}  " + msg)

                setRadProPWM()

                msg = f"Scanning: Duty: {g.RadProDutycycle:6.6g} %   @Freq: {g.RadProFrequency:0.6g} Hz"

        # Volt Scan
            elif g.RadProScanType == "Volt":
                ## for scan of voltage; compare with measurement

                if g.RadProScanUp:  g.RadProVoltage += g.RadProScanVstep
                else:               g.RadProVoltage -= g.RadProScanVstep

                if   g.RadProVoltage >= g.RadProScanVmax: g.RadProScanUp = False
                elif g.RadProVoltage <= g.RadProScanVmin:
                    ydprint(defname, "elif g.RadProVoltage <= g.RadProScanVmin")
                    g.STOPlogging = True
                    setRadProVoltage(g.RadProVoltageDefault)
                    g.RadProScanType = "Off"
                    g.RadProScanUp = True
                    return

                setRadProVoltage(g.RadProVoltage)
                msg = f"Scanning: Voltage: Target:{g.RadProVoltage:0.6g} V   @PWM:({g.RadProFrequency:0.6g} Hz / {g.RadProDutycycle:0.6g} %)"


            icdprint(defname, msg)
            QueuefPrint(f"{stime()}  " + msg)


def THREAD_RadPro_fetchValues(varlist):
    """get all data for vars in varlist for LOCAL storage"""

    ### CPM by RadPro:                  - is now done via formula RADPROCPM()
    ### clock drift                     - is now done via formula RADPROCLOCKDRIFT()
    ### get Hist to obtain its len      - is now done via formula RADPROHISTLEN()

    start   = time.time()
    defname = gd(sys._getframe().f_code.co_name)

    ### CPS: get from (cumulative) tubePulseCount
    # 1) find the delta-counts
    #    takes 2 ... 7 ms
    command                     = "GET tubePulseCount"
    try:
        qstr                    = queryRadPro(command)
        if qstr > "": cpsPulseCount = int(qstr)
        else:         cpsPulseCount = g.NAN
    except Exception as e:
        exceptPrint(e, defname + f"Failure with query command: {command}")
        cpsPulseCount = g.NAN

    cpsPulseCountDelta          = cpsPulseCount - g.RadProLastCPSPulseCount
    g.RadProLastCPSPulseCount   = cpsPulseCount

    # 2) find the delta-time
    CPSTime                     = time.time()
    CPSTimeDelta                = CPSTime - g.RadProLastCPSTime     # in sec; ideally would be exactly 1 sec, no decimals
    g.RadProLastCPSTime         = CPSTime
    CPScorr                     = round(cpsPulseCountDelta / CPSTimeDelta, 0)
    # rdprint(defname, f"CPSTimeDelta: {CPSTimeDelta:0.4f}  CPScorr: {CPScorr}  cpsPulseCountDelta: {cpsPulseCountDelta}")

    if CPScorr == float(cpsPulseCountDelta):    # the correction for time difference was not big enough to change the value
        CPS = cpsPulseCountDelta
        g.RadProLast60CPS.append(CPS)

        ### ignore CPM value unless at least 2 CPS values in last 60 sec were registered
        if len(g.RadProLast60CPS) > 2:  CPM = float(round(np.nansum(g.RadProLast60CPS) / len(g.RadProLast60CPS) * 60, 0))
        else:                           CPM = g.NAN
        # rdprint(defname, f"CPS: {CPS:0.4f}  CPM: {CPM}  len(RadProLast60CPS): {len(g.RadProLast60CPS)}")

    else:
        ### corrected counts differ too much from reading; ignore it
        CPS = g.NAN
        CPM = g.NAN
        if g.LogReadings > 1:   # ignore the first reading; it will always be NAN
            QueuefPrint(f"{stime()}  RadPro Cycle Dur ≠ 1 sec: {CPSTimeDelta:0.3f} sec  CPM:{CPM}   CPS:{CPS}")

    totalDur = (time.time() - start) * 1000
    # iydprint(defname, f"Dur total: {totalDur:0.3f} ms")

    ### made inactive; now using fixed Dur of 60 ms
    # if totalDur > g.RadPro_DurAllCalls:
    #     g.RadPro_DurAllCalls = totalDur

    # fill local RadProValues
    ### The duration of all calls is a minimum of 4.1 ms, and has reached a max of 149 ms.
    ### Poisson check of durations show 100% of all calls are under 150 ms; "most" are under 60 ms
    for vname in varlist:
        if   "CPM"      in vname:       val = CPM
        elif "CPS"      in vname:       val = CPS
        elif "Temp"     in vname:       val = getRadProFreq()
        elif "Press"    in vname:       val = getRadProDuty()
        # elif "Humid"    in vname:       val = g.RadProVoltage if (g.RadProScanType in ("Off", "Volt")) else g.NAN
        elif "Humid"    in vname:       val = g.RadPro_DurAllCalls
        elif "Xtra"     in vname:       val = totalDur                  # this data call only
        g.RadProValues[vname] = val

    vprintLoggedValues(defname + " ", varlist, g.RadProValues, totalDur)


### control
    ### 1)  set the Voltage to compensate drop by CPS (if enabled); mimic PI control
    if g.RadProHVControl[0] and (g.RadProScanType == "Off"):
        if not np.isnan(CPS):
            newvoltage                 = g.RadProVoltageDefault + g.RadProHVControl[2] * CPS
            deltavoltage               = g.RadProVoltage - newvoltage
            g.RadProHVControlDeltaSum += deltavoltage
            msg = f"Current Voltage: {g.RadProVoltage}  PI-Voltage: {newvoltage}   Delta: {deltavoltage:+0.2f}  SumDelta: {g.RadProHVControlDeltaSum:0.6g}"
            if abs(g.RadProHVControlDeltaSum) > g.RadProHVControl[1]:
                mdprint(defname, msg,  f" --> change to newvoltage: ", newvoltage)
                g.RadProHVControlDeltaSum = 0
                setRadProVoltage(newvoltage)
                msg = f"Set Voltage: {g.RadProVoltage:0.2f} V  using Freq: {g.RadProFrequency:0.2f} Hz  Duty: {g.RadProDutycycle:0.2f} %"
                mdprint(defname, msg)
                QueuefPrint(f"{stime()} {msg}", color="<blue>")
                QueueSoundDBG("geiger")
            else:
                mdprint(defname, msg,  f" -->  NOT changing voltage")


def terminateRadPro():
    """Close device"""

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    errmsg = ""
    g.Devices["RadPro"][g.CONN] = False
    g.RadProPort                = "auto"
    g.RadProLastCPSTime         = g.NAN
    g.RadProLastCPSPulseCount   = g.NAN

    g.RadProThreadRun = False
    g.RadProThread.join()

    # verify that thread has ended, but wait not longer than 5 sec (takes 0.006...0.016 ms)
    start = time.time()
    while g.RadProThread.is_alive() and (time.time() - start) < 5:
        pass

    msgalive = "is alive" if g.RadProThread.is_alive() else "NOT alive"
    dprint(defname, f"thread-status: {msgalive} after:{1000 * (time.time() - start):0.3f} ms")

    dprint(defname, "Terminated")
    setIndent(0)

    return errmsg


def queryRadPro(request, port="default"):
    """Query the RadPro device with a command 'request'"""
    # return: str of scrubbed, downloaded byte-data; empty str on failure

    ### begin local defs #################################################################################################
    def verifyData(DataStr):
        """
        Check the data for validity, and return:
        on ok:  cleaned data (without ok at Start and LF at end)
        else:   empty string ("")
        """

        defname = gd(sys._getframe().f_code.co_name)
        # rdprint(defname, f"DataStr: {DataStr}")

        if 0:       # print some query details on size, Dur, speed"""
            lendata = len(DataStr)
            wspeed  = g.NAN if wdur == 0 else wcnt    / wdur
            rspeed  = g.NAN if rdur == 0 else lendata / rdur
            tspeed  = g.NAN if tdur == 0 else lendata / tdur

            plimit  = 60    # print-length limit
            breclim = brec[:plimit] + (b"..." if len(brec) > plimit else b"")
            msg     = f"{request:30s} Bytes: W:{wcnt:<0.0f} R:{lendata:<3d}  Dur[ms]: W:{wdur:<3.2f} R:{rdur:<3.2f} Ttl:{tdur:<3.2f}  "
            msg    += f"Speed [kB/s]: W:{wspeed:<3.1f} R:{rspeed:<3.1f} Ttl:{tspeed:<3.1f}  resp:{breclim}"
            mdprint(defname, msg)

        # if DataStr == "":               return ("",                  f"Bad data - Empty DataStr: '{DataStr}'")       # empty DataStr
        # if DataStr.startswith("OK"):    return (DataStr.strip()[3:], f"Good Data: '{DataStr}'")                      # skip the initial "OK "
        # else:                           return ("",                  f"Bad data - No initial OK: '{DataStr[:50]}'")  # missing initial OK

        # return DataStr.replace("OK ", "")
        return DataStr.strip().replace("OK ", "")

    ### end local defs #################################################################################################

    global wdur, rdur, tdur

    tstart  = time.time()
    defname = gd(sys._getframe().f_code.co_name)

    endchars    = "\r\n"
    response    = ""                                        # default response on failure

    if port == "default":  port = g.RadProPort
    # mdprint(defname, "port: ", port, "   ", type(port))

    ### is the port present?
    if not os.path.exists(port):
        msg = f"FAILURE: Port: {port} does NOT exist!"
        edprint(defname, msg)
        efprint(msg)
        return ""

    try:
        ### port is verified to be present
        ### using serial port with context manager ######################################################################
        ostart = time.time()
        with serial.Serial( port          = port,
                            baudrate      = g.RadProBaud,
                            timeout       = g.RadProTimeoutR,
                            write_timeout = g.RadProTimeoutW,
                            ) as RPser:
            # gdprint(defname, f"Dur Opening : {(time.time() - ostart)*1e3:0.3f} ms")        # Dur Opening : 0.610 ms

            tstart = time.time()
            RPser.reset_input_buffer()
            RPser.reset_output_buffer()
            RPser.flush()
            # gdprint(defname, f"Dur Reset   : {(time.time() - tstart)*1e3:0.3f} ms")         # Dur Reset   : 0.007 ms

            # write
            try:
                wstart   = time.time()
                wcnt     = g.NAN
                brequest = (request + endchars).encode("ascii", errors='replace')   # are there ever errors on encoding?
                wcnt     = RPser.write(brequest)                                    # wcnt= no of Bytes written

            except serial.SerialTimeoutException as e:                              # this exception ONLY on WRITE timeout !
                wdur = 1000 * (time.time() - wstart)                                # in ms
                exceptPrint(e, defname + f"FAILURE Timeout {wdur} sec on WRITING port:{port}; request: '{request}'")

            except Exception as e:
                exceptPrint(e, defname + f"FAILURE writing to serial port:{port}; request: '{request}'")

            wdur = 1000 * (time.time() - wstart)                                    # in ms
            # gdprint(defname, f"Dur Opening + Writing: {(time.time() - ostart)*1e3:0.3f}")

            # read
            try:
                brec   = b""
                rstart = time.time()
                sstart = rstart
                while True:
                    time.sleep(0.002)    # sec                    # 2 ms wait gets b'GET tubePulseCount\r\n' result in 1st cycle

                    newBytes = RPser.in_waiting
                    if newBytes == 0:
                        if (time.time() - rstart) > 3: break      # 3 sec warten - reicht das?
                    else: ### newbytes is > 0
                        newTime = time.time()
                        if newTime - sstart > 2: break
                        sstart  = newTime
                        brec += RPser.read(newBytes)

                    if brec.endswith(b"\r\n"): break
                    # gdprint(defname, f"next turn - brec: {brec}")

                # gdprint(defname, f"Dur Opening + Writing + Reading: {(time.time() - ostart)*1e3:0.3f}  brec: {brec}")

                # ### testing - print each line
                # if g.debug and "datalog" in request:
                #     dprint(defname, f"request: {request}")
                #     lasttime  = g.NAN
                #     lastcount = g.NAN
                #     for i, recs in enumerate(brec.split(b";")):
                #         try:
                #             rec = recs.split(b",")
                #             rec[0] = int(rec[0].decode())
                #             rec[1] = int(rec[1].decode())
                #             dt  = rec[0] - lasttime
                #             lasttime = rec[0]
                #             dc  = rec[1] - lastcount
                #             lastcount = rec[1]
                #         except Exception as e:
                #             if not rec[0].startswith(b"OK") : exceptPrint(e, "recs")
                #             dt = g.NAN
                #             dc = g.NAN

                #         print(f"{' ' * 32}i: {i:<5d}:   recs: {str(recs):30s}  dt: {dt:<10.0f}  dc: {dc:<10.0f}")
                # ### end

                if len(brec) < 80: brectrim = brec
                else:              brectrim = f"{brec[:40]} ... {brec[-40:]}"
                dprint(defname, f"port: '{port}'  requ: {str(brequest):10s}  resp: Dur:{(time.time() - rstart):0.1f}sec len:{len(brec)}  {brectrim}")

                brec = brec.strip()       # remove LF or CRLF ending

            except Exception as e:
                exceptPrint(e, defname + f"FAILURE reading serial request: '{request}'")
                brec     = b""

            rdur = 1000 * (time.time() - rstart)                                    # in ms
            ### serial port is now CLOSED again ###########################################################

    except Exception as e:
        exceptPrint(e, f"{defname} opening serial with requ: '{request}'")
        QueuefPrint("RadPro Failure Opening Serial: " + str(e))

    else:
        # rdprint(defname, "brec: ", brec)
        if rdur >= g.RadProTimeoutRHist * 1000:      # timeout R; brec kann trotzdem ok sein, siehe datalog!
            mdprint(defname, f"CAUTION: request:'{request}' --- EXCEEDED READ-TIMEOUT --- Dur: {rdur / 1e3:0.3f} sec")

        tdur        = 1000 * (time.time() - tstart) # used in verify
        response = verifyData(brec.decode("ascii", errors='replace'))  # with errors='replace' no further exception possible(?)
        # rdprint(defname, "response: ", response)

        # gdprint(defname, f"Dur Opening + Writing + Reading + verifying: {(time.time() - ostart)*1e3:0.3f} response: {response}")


    # mdprint(defname, f"returning: '{response}'")
    return response     # response is type str; it is ascii-decoded brec, like: 'FNIRSI GC-01 (CH32F103C8);Rad Pro 2.0.3;88eb5698'


def getClockDrift():
    """check the Device Clock Drift"""

    defname = gd(sys._getframe().f_code.co_name)

    if not g.logging:
        g.RadProClockDrift     = getRadProDeltaTime()
        g.RadProClockDriftFrom = num2datestr(time.time())

    if   np.isnan(g.RadProClockDrift):
                                       msg = f"<red>Device Clock cannot be read"
                                       QueueSoundDBG("burp")
    elif abs(g.RadProClockDrift) <= 1: msg = f"Device Clock is same as Computer's within 1 sec"
    elif     g.RadProClockDrift  >  1: msg = f"Device Clock is slower than Computer's by {abs(g.RadProClockDrift):0.0f} sec"
    else:                              msg = f"Device Clock is faster than Computer's by {abs(g.RadProClockDrift):0.0f} sec"

    g.RadProClockDriftMsg = msg


#info
def getInfoRadPro(extended=False):
    """Return RadPro info"""

    defname = gd(sys._getframe().f_code.co_name)

    if g.logging:
        if  g.RadProFlagInfo == 0:
            if extended: g.RadProFlagInfo    = 2
            else:        g.RadProFlagInfo    = 1
            return "Please Wait ..."

    info = ""
    if g.RadProHardwareId is not None:
        info += "Configured Connection:        Port:'{}' Baud:{} Timeouts[s]: R:{} W:{}\n".format(
                                                                                                    g.RadProPort,
                                                                                                    g.RadProBaud,
                                                                                                    g.RadProTimeoutR,
                                                                                                    g.RadProTimeoutW,
                                                                                                 )

    if not g.Devices["RadPro"][g.CONN]:
        info += "<red>Device is not connected.</red>\n"
    else:
        # chiptype  = "GEEHY"      if "APM32" in g.RadProHardwareId else "WCH"
        # casecolor = "Blue Case"  if "APM32" in g.RadProHardwareId else "Yellow Case"

        if   "APM32" in g.RadProHardwareId:             # my blue GC-01: 'FNIRSI GC-01 (APM32F103CB);Rad Pro 2.0.2;7907521b'
            chiptype  = "GEEHY"
            casecolor =  "Blue Case"
        elif "CH32"  in g.RadProHardwareId:             # my yellow case: 'FNIRSI GC-01 (CH32F103C8);Rad Pro 2.0.3;88eb5698'
            chiptype  = "WCH"
            casecolor =  "Yellow Case"
        elif "GMC-800"  in g.RadProHardwareId:          # GQ GMC-800
            chiptype  = "unknown"
            casecolor = "GQ GMC-800"
        else:                                           # any other?
            chiptype  = "unknown"
            casecolor = "unknown"

        if g.RadProVoltageDefault == "off":     AVoltConfig = "Left as configured at device"
        else:                                   AVoltConfig = f"{g.RadProVoltageDefault:0.6g} V"
        getClockDrift()
        info += f"Connected Device:             {g.RadProHardwareId}  Chip:{chiptype}  '{casecolor}'\n"
        info += f"Firmware Version:             {g.RadProSoftwareId}\n"
        info += f"Device Clock Drift:           {g.RadProClockDrift:0.0f} sec  (checked @ Computer Time: {g.RadProClockDriftFrom})\n"
        info += f"                              {g.RadProClockDriftMsg}\n"
        info += f"Configured Anode Voltage:     {AVoltConfig}\n"
        info += f"Configured Variables:         {g.RadProVariables}\n"
        info += getTubeSensitivities(g.RadProVariables)

        if extended:
            info += "\n"
            info += "Extended:\n"
            try:
                info += "Anode Voltage under Control:\n"
                if g.RadProHVControl[0]:
                    TargetVolt      = f"{g.RadProVoltage:0.6g} V"    if g.RadProScanType == 'Off' else 'inactive during scanning'
                    ControlTime     = f'{g.RadProHVControl[1]:0.6g}' if g.RadProScanType == 'Off' else 'inactive during scanning'
                    ControlStrength = f'{g.RadProHVControl[2]:0.6g}' if g.RadProScanType == 'Off' else 'inactive during scanning'
                else:
                    TargetVolt      = "Off"
                    ControlTime     = "Off"
                    ControlStrength = "Off"

                info += f"   Voltage Control Target:    {TargetVolt}\n"
                info += f"   Voltage Control Time Cnst: {ControlTime}\n"
                info += f"   Voltage Control Strength:  {ControlStrength}\n"

                if   g.RadProScanType == "Off":  info += f"Scanning:                     {g.RadProScanType}\n"
                elif g.RadProScanType == "Freq": info += f"Scanning:                     On: '{g.RadProScanType}'   {g.RadProScanFmin}...{g.RadProScanFmax} Hz  @{g.RadProScanFduty} %\n"
                elif g.RadProScanType == "Duty": info += f"Scanning:                     On: '{g.RadProScanType}'   {g.RadProScanDmin}...{g.RadProScanDmax} %  @{g.RadProScanDfreq} Hz\n"
                elif g.RadProScanType == "Volt": info += f"Scanning:                     On: '{g.RadProScanType}'   {g.RadProScanVmin}...{g.RadProScanVmax} V  \n"

                info += f"Tube Freq(Volt) @ DC=50%:     {g.RadProVoltageConfigStr}\n"
                info += f"Tube PWM Frequency:           {float(queryRadPro('GET tubeHVFrequency'))      :0.6g} Hz\n"
                info += f"Tube PWM Duty Cycle:          {float(queryRadPro('GET tubeHVDutyCycle')) * 100:0.6g} % \n"
            except Exception as e:
                exceptPrint(e, "Failure getting PWM Settings")

            try:
                dtimestmp = int(queryRadPro("GET deviceTime"))     # convert to int from str
            except Exception as e:
                exceptPrint(e, "no timestamp from device")
                dtimestmp = g.NAN

            try:
                info += f"Device Time:                  {num2datestr(dtimestmp)}  timestamp: {dtimestmp}\n"
                info += f"Device ID:                    {g.RadProDeviceId}\n"
                info += f"Device Battery Voltage:       {queryRadPro('GET deviceBatteryVoltage')} V\n"
                info += f"Tube life time:               {queryRadPro('GET tubeTime')}\n"
                info += f"Tube life pulse count:        {queryRadPro('GET tubePulseCount')}\n"
                info += f"Tube rate:                    {queryRadPro('GET tubeRate')} CPM\n"
                # info += f"Tube conversion factor:       {queryRadPro('GET tubeConversionFactor')} CPM/(µSv/h)\n"  # not used in RadPro 3.x
                info += f"Tube dead time:               {queryRadPro('GET tubeDeadTime')} s\n"
                info += f"Tube dead-time compensation:  {queryRadPro('GET tubeDeadTimeCompensation')} s\n"
                # info += f"Tube background compensation: {queryRadPro('GET tubeBackgroundCompensation')} CPM\n"    # not used in RadPro 3.x
            except Exception as e:
                msg   = "Failure getting Extended Info"
                info += msg + "\n"
                exceptPrint(e, defname + msg)

    return info


def getCPMRadPro():
    """get CPM from RadPro's command 'GET tubeRate'"""

    defname = gd(sys._getframe().f_code.co_name)

    try:
        qstr = queryRadPro("GET tubeRate")
        if qstr > "":   cpmTR = float(qstr)                             # would except if qstr == ""
        else:           cpmTR = g.NAN
    except Exception as e:
        exceptPrint(e, defname)
        cpmTR = g.NAN

    # mdprint(defname, "CPM: ", cpmTR)
    return cpmTR


def getValuesRadPro(varlist):
    """Read data from the locally held vars; set them to NAN after readout"""

    start   = time.time()
    defname = gd(sys._getframe().f_code.co_name)

    # rdprint(defname, "g.RadProValues: ", g.RadProValues)
    alldata = {}
    for vname in varlist:
        if vname in g.RadProValues.keys():
            alldata[vname]        = applyValueFormula(vname, g.RadProValues[vname], g.ValueScale[vname])
            g.RadProValues[vname] = g.NAN   # reset g.RadProValues to NAN after reading

    vprintLoggedValues(defname, varlist, alldata, (time.time() - start) * 1000)

    return alldata


def loadHistoryRadPro(sourceHist):
    """Load history from device"""

    start = time.time()

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    fprint(f"Loading data from device: '{sourceHist}'")
    QtUpdate()

    # get Hist as list
    Hist, bytecount, Dur = getHistRadPro()  # get full Hist

    # save data to database
    historyDB = []
    for i, HisRecord in enumerate(Hist):
        # rdprint(defname, "HisRecord: ", HisRecord)    # loadHistoryRadPro: HisRecord: [1780741889,  31, nan, 60,          31]
                                                        # loadHistoryRadPro: HisRecord: [1780742009,  13, nan, 60,          13]
                                                        # loadHistoryRadPro: HisRecord: [1780742069,  35, nan, 60,          35]
                                                        # HistData.append(              [record_,    cpm, cps, delta_time,  delta_pulse_count])
                                                        #                                timestamp             between      pulse delta between
                                                        #                                                      2 records    2 records;
                                                        #                                                                   same as CPM
                                                        #                                                                   if delta_time==60
        try:
            # if i>111: HisRecord[0] = g.NAN  # testing only
            DT    = num2datestr(HisRecord[0]) # DateTime str
            cpm   = HisRecord[1]              # CPM:  counts per min
            cps   = HisRecord[2]              # CPS:  counts per sec
            temp  = HisRecord[3]              # delta_time to previous record in sec
            press = HisRecord[4]              # pulse delta between 2 records (same as CPM if delta_time==60)
        except Exception as e:
            exceptPrint(e, f"Converting HisRecord DateTime to timestamp. HisRecord: {HisRecord}")
            DT, cpm, cps, temp, press = [g.NAN] * 5

        if not g.debug:                       # do not show details to user unless with debug==True
            temp  = g.NAN
            press = g.NAN

        historyDB.append(
            [i,
             DT,

             cpm,
             cps,
             None,
             None,

             None,
             None,
             None,
             None,

             temp,
             press,
             None,
             None,
            ]
        )

    # updating database - SQL Device
    gsup_sql.DB_insertDevice(g.hisConn, stime(), str(g.RadProHardwareId))

    # updating database -  SQL Comments
    gsup_sql.DB_insertComments(g.hisConn, [
                                            ["HEADER",  None, "File created by reading history from device"],
                                            ["ORIGIN",  None, "Download from device"],
                                            ["DEVICE",  None, str(g.RadProHardwareId)],
                                            ["COMMENT", None, "CPM: Counts per 1 min; Temp: Delta t[sec] to prev. record"],
                                          ])

    # updating database - SQL Data
    gsup_sql.DB_insertData(g.hisConn, historyDB)

    lenhist  = len(historyDB)                   # no of records
    duration = time.time() - start              # sec
    rec_rate = lenhist   / duration             # records / sec
    byterate = bytecount / duration / 1000      # kilobytes / sec
    msg      = f"Done. Got {lenhist} records with {bytecount:,d} bytes in {duration:0.1f} s;  {rec_rate:0.0f} rec/s  ({byterate:0.1f} kB/s)"
    dprint(defname, msg)
    fprint(msg)
    setIndent(0)

    return (0, "")


def getHistRadPro(startTime=0):
    """Download History from Counter"""

    # return: - List of Hist records
    #         - count of downloaded bytes
    #         - duration of full processing

    # - high count rates
    # - run: /RadPro-Hist-Len check_#2.logdb
    #    143, 2024-04-11 18:19:57,  2367.000
    #    144, 2024-04-11 18:20:00,  1861.000  delta = 506   /8 = 63.25

    # Quote: "Data logging can store up to 5060 data points. At normal radiation levels, this allows for
    #         3 days of data at 1-minute intervals, 8 days at 5-minute intervals, 17 days at 10-minute
    #         intervals, 52 days at 30-minute intervals, and 105 days at 60-minute intervals."

    ###################################################################################################
    def printRecordInfo():
        """print only first, last records, and those different from delta_time==60"""

        # if    delta_time == 60:
        #     sixty        += 1
        #     non60         = False

        # elif  np.isnan(delta_time):
        #     non60         = True

        # elif  delta_time >  60:
        #     sixtyplus    += 1
        #     non60         = True

        # else:
        #     sixtyminus   += 1
        #     non60         = True

        # sixtyall = sixty + sixtyplus + sixtyminus
        # sixtypct = sixty / sixtyall if sixtyall > 0 else g.NAN

        ilimit      = 6                                         # 6 records
        conditionLo = index < ilimit                            # first and last ilimit records
        conditionHi = index > (len(records) - ilimit)           # first and last ilimit records

        if conditionLo or conditionHi:
            msg  = f"index:{index:6d}  time:{record_time:10d} {num2datestr(record_time):19s}  pls:{record_pulse_count:7d}  "
            msg += f"dtime:{delta_time:4.0f}  dpls:{delta_pulse_count:<4.0f}   CPM:{cpm:5.1f} "
            # msg += f". sixty:{sixty:<5.0f} ({sixtypct:<6.1%}) >:{sixtyplus:<3.0f} <:{sixtyminus:<3.0f}"
            cdprint(defname, msg)

    ###################################################################################################

    defname = gd(sys._getframe().f_code.co_name)

    t1 = time.time()
    t2 = startTime
    dprint(defname, f"time: {t1}  startTime: {t2}  Deltatime: {t1 - t2:0.0f}")

    ### get records since "startTime" - use startTime==0 to fetch all records
    ### make startTime to 'int'       - starttime MUST NOT have decimals !
    ### like:  qstr[0:100]: time,tubePulseCount;1780418549,17250908;1780418609,17251181;1780418669,17251455;1780418729,17251735;
    Hstart  = time.time()
    qstr    = queryRadPro(f"GET datalog {int(startTime)}")
    Hdur1   = 1000 * (time.time() - Hstart) # e.g.: Got 3036 records in 3.1 s;  967 rec/s  (19.4 kB/s)

    # qstrmsg = f"qstr: len: {len(qstr)} type: {type(qstr)}"
    qstrmsg = f"qstr: len: {len(qstr)}"
    if len(qstr) > 50 : qstrmsg += f"  '{qstr[0:50]} ... {qstr[-50:]}'"
    else:               qstrmsg += f"  '{qstr}'"
    cdprint(defname, qstrmsg)

    ### updating database, but only if Hist downlaod was requested - SQL Binary (of History)
    if g.hisConn is not None:
        gsup_sql.DB_insertBin (g.hisConn, bytes(qstr, "ASCII"))

    records = qstr.split(";")               # like: '1713200682,12713637;' as: (timestamp, cumul-count)
    cdprint(defname, f"Total no of data records: {len(records) - 1} (+1 for header)", )

    # parse the records and create list of HistData records
    last_time           = g.NAN
    last_pulse_count    = g.NAN
    HistData            = []
    for index, record in enumerate(records):
        if index == 0:                                   # skipping the header line: 'time,tubePulseCount;'
            cdprint(defname, f"index:{index:6d}  header: '{record}'")
            continue

        values = record.split(",", 1)                    # 'values' is list of strings; len(list) == 2 !
        if len(values) != 2:
            rdprint(defname, f"Record '{record}' malformed (too many commas)")
            continue

        try:
            if values[0] > "":
                record_time     = int(values[0])                            # unix time stamp
            else:
                record_time     = g.NAN
                rdprint(defname, f"ERROR: index: {index}  values[0]: '{values[0]}' has empty value!")
                continue                                                    # without timestamp the record has no value

            if values[1] > "":
                record_pulse_count  = int(values[1])                        # cumulative counts
            else:
                record_pulse_count  = g.NAN
                rdprint(defname, f"ERROR: values[1] is empty!")

            delta_time          = record_time - last_time                   # in sec
            last_time           = record_time

            delta_pulse_count   = record_pulse_count - last_pulse_count     # in counts
            last_pulse_count    = record_pulse_count

            ### fixing to correct for delta_time != (1, or 60); otherwise kills Poissonian!
            cpm = g.NAN
            cps = g.NAN
            if   delta_time == 60:
                cpm = delta_pulse_count
            elif delta_time == 1:
                cps = delta_pulse_count
                cpm = cps * 60
            elif delta_time == 0:
                pass
            else:
                scalecount = delta_pulse_count / delta_time * 60
                if not np.isnan(scalecount):    cpm = int(scalecount + 0.5) # rounding to int number
                else:                           cpm = g.NAN

            if g.debug: printRecordInfo()

            if cpm < 0 or cps < 0 or delta_time > 3600 or delta_pulse_count < 0:
                cpm, cps, delta_time, delta_pulse_count  = [g.NAN] * 4

            if not np.isnan(record_time):
                HistData.append([record_time, cpm, cps, delta_time, delta_pulse_count])

        except Exception as e:
            exceptPrint(e, defname + "Error while parsing records")

    Hdur2 = 1000 * (time.time() - Hstart)                               # 20 ... 30 ms länger als Hdur1
    cdprint(defname, f"Hist: Durations [ms]: get:{Hdur1:0.1f}  processing: {Hdur2 - Hdur1:0.1f}  total: {Hdur2:0.1f}")

    return (HistData, len(qstr), (Hdur1, Hdur2))


def getRadProDeltaTime():
    """
    reads the timestamp from device and computer
    return: on success: delta time 'Computer minus Device' in sec with 1 sec resolution
            on failure: NAN
    """

    defname = gd(sys._getframe().f_code.co_name)

    try:
        dtimestamp = queryRadPro("GET deviceTime")
        # rdprint(defname, f"devtimestmp: '{dtimestamp}'")
        if dtimestamp > "": time_device   = int(dtimestamp)
        else:               time_device   = g.NAN
        time_computer = int(time.time())
        time_delta    = time_computer - time_device
        # gdprint(defname, f"Clock: computer:{time_computer}, device:{time_device}, Delta CD:{time_delta:+0.3f}"
    except Exception as e:
        exceptPrint(e, defname + f"FAILURE getting timestamps; computer: '{time_computer}'  RadPro: '{dtimestamp}'")
        time_delta = g.NAN

    return time_delta


def setRadProDateTime(verbose=False):
    """Set RadPro DateTime to ComputerTime"""

    if g.logging and g.RadProFlagDateTime == False:
        g.RadProFlagDateTime = True
        return

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    ctime = int(time.time())                           # cut off the decimals from time.time() by int()
    resp  = queryRadPro(f"SET deviceTime {ctime}")     # resp is empty
    msg   = f"{stime()}  RadPro DateTime was set to Computer DateTime"
    # if verbose:
    #     QueuefPrint(header("Setting RadPro DateTime"))
    #     QueuefPrint(msg)
    dprint(defname, msg)

    setIndent(0)


def getRadProDuty():
    """get the Duty Cycle in %"""

    defname = gd(sys._getframe().f_code.co_name)

    hvdc = queryRadPro('GET tubeHVDutyCycle')
    try:
        if hvdc > "": fhvdc = float(hvdc) * 100
        else:         fhvdc = g.NAN
    except Exception as e:
        exceptPrint(e, defname)
        fhvdc = g.NAN

    return fhvdc


def getRadProFreq():
    """get the Freq in Hz"""

    defname = gd(sys._getframe().f_code.co_name)

    hvfreq = queryRadPro('GET tubeHVFrequency')
    try:
        if hvfreq > "": fhvfreq = float(hvfreq)
        else:           fhvfreq = g.NAN

    except Exception as e:
        exceptPrint(e, defname)
        fhvfreq = g.NAN

    return fhvfreq


def editRadProPWM():
    """Enter values for Freqency and Duty Cycle"""

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    fbox = QFormLayout()
    fbox.setFieldGrowthPolicy (QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

    ftitle = QLabel("Frequency [Hz]\n(100 Hz ... 100 kHz)      ")
    QfreqL = QLineEdit()
    QfreqL.setToolTip("The PWM Frequency of the HV Generator")
    QfreqL.setText(f"{g.RadProFrequency:0.5g}")
    fbox.addRow(ftitle, QfreqL)

    dtitle = QLabel("Duty Cycle [%]\n(0 ... 100%)")
    QdutyL = QLineEdit()
    QdutyL.setToolTip("The PWM Duty Cycle of the HV Generator")
    QdutyL.setText(f"{g.RadProDutycycle:0.5g}")
    fbox.addRow(dtitle, QdutyL)

    # Dialog box
    d = QDialog()
    d.setWindowIcon(g.iconGeigerLog)
    d.setFont(g.fontstd)
    d.setWindowTitle("Set RadPro PWM Values")
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.setMinimumWidth(200)

    # Buttons
    bbox = QDialogButtonBox()
    bbox.setStandardButtons(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok )
    bbox.accepted.connect(lambda: d.done(1))
    bbox.rejected.connect(lambda: d.done(-1))

    layoutV = QVBoxLayout(d)
    layoutV.addLayout(fbox)
    layoutV.addWidget(bbox)

    retval = d.exec()
    #print("reval:", retval)

    if retval != 1:
        # ESCAPE key or Cancel Button pressed
        dprint(defname + "Canceling; no changes made")

    else:
        # OK pressed
        QueuefPrint(header("RadPro Device PWM Settings"))

        try:
            fval = clamp(float(QfreqL.text().strip().replace(",", ".")), 100, 100000)   # freq
            dval = clamp(float(QdutyL.text().strip().replace(",", ".")),   0,    100)   # duty
        except Exception as e:
            msg = "getting freq and duty values"
            exceptPrint(e, msg)
            QueuefPrint("FAILURE " + msg)
            fval = g.RadProFrequencyDefault
            dval = g.RadProDutycycleDefault

        g.RadProFrequency = round(fval, 2)
        g.RadProDutycycle = round(dval, 2)

        fmsg = f"{'PWM Frequency  - Attempted setting:      ':30s} {g.RadProFrequency:0.2f} Hz"
        dmsg = f"{'PWM Duty Cycle - Attempted setting:      ':30s} {g.RadProDutycycle:0.2f} %"
        QueuefPrint(fmsg)
        QueuefPrint(dmsg)
        dprint(defname, fmsg)
        dprint(defname, dmsg)

        setRadProPWM()

        fmsg = f"{'PWM Frequency  - RadPro reported setting:':30s} {getRadProFreq():0.2f} Hz"
        dmsg = f"{'PWM Duty Cycle - RadPro reported setting:':30s} {getRadProDuty():0.2f} %"
        QueuefPrint(fmsg)
        QueuefPrint(dmsg)
        dprint(defname, fmsg)
        dprint(defname, dmsg)

    setIndent(0)


def editRadProVoltage():
    """Set the voltage by defining PWM Freqency and Duty Cycle"""

    defname = gd(sys._getframe().f_code.co_name)

    # ### No PWM unless RadProVoltageDefault is not off!
    # if g.RadProVoltageDefault == "off":
    #     fprint(header("Set RadPro Voltage"))
    #     msg = "Cannot Edit voltage as RadProVoltageDefault is 'off' in config!"
    #     iydprint(defname, msg)
    #     qefprint(msg)
    #     return

    dprint(defname)
    setIndent(1)

    fbox = QFormLayout()
    fbox.setFieldGrowthPolicy (QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

    Vtitle = QLabel("Anode-Voltage [V]\n(200 ... 800 Volt)      ")
    QVoltL = QLineEdit()
    QVoltL.setToolTip("The Anode-Voltage")
    QVoltL.setText(f"{g.RadProVoltage:0.5g}")
    fbox.addRow(Vtitle, QVoltL)

    # Dialog box
    d = QDialog()
    d.setWindowIcon(g.iconGeigerLog)
    d.setFont(g.fontstd)
    d.setWindowTitle("Set RadPro Voltage")
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.setMinimumWidth(200)

    # Buttons
    bbox = QDialogButtonBox()
    bbox.setStandardButtons(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok )
    bbox.accepted.connect(lambda: d.done(1))
    bbox.rejected.connect(lambda: d.done(-1))

    layoutV = QVBoxLayout(d)
    layoutV.addLayout(fbox)
    layoutV.addWidget(bbox)

    retval = d.exec()
    #print("reval:", retval)

    if retval != 1:
        # ESCAPE key or Cancel Button pressed
        dprint(defname + "Canceling; no changes made")

    else:
        # OK pressed
        QueuefPrint(header("RadPro Device Anode Voltage"))

        try:
            volt = clamp(float(QVoltL.text().strip().replace(",", ".")), 200, 800)
        except Exception as e:
            msg = "getting volt value"
            exceptPrint(e, msg)
            QueuefPrint("FAILURE " + msg)

        g.RadProVoltage        = round(volt, 2)
        g.RadProVoltageDefault = g.RadProVoltage

        Vmsg = f"{'Voltage  - Attempted setting:        ':30s} {g.RadProVoltage:0.2f} V"
        QueuefPrint(Vmsg)
        dprint(defname, Vmsg)

        setRadProVoltage(g.RadProVoltageDefault)

        Vmsg = f"{'         - RadPro reported  PWM Freq:':30s} {g.RadProFrequency:0.2f} Hz"
        QueuefPrint(Vmsg)
        dprint(defname, Vmsg)

        Vmsg = f"{'         - RadPro reported  PWM Duty:':30s} {g.RadProDutycycle:0.2f} Hz"
        QueuefPrint(Vmsg)
        dprint(defname, Vmsg)

    setIndent(0)


def setRadProPWM():
    """set freq: in Hz,  duty: in %"""

    if g.RadProHardwareId is None: return g.NAN

    defname = gd(sys._getframe().f_code.co_name)

    queryRadPro(f"SET tubeHVFrequency {f'{g.RadProFrequency      :0.2f}'}")       # queryRadPro return is here always==""
    queryRadPro(f"SET tubeHVDutyCycle {f'{g.RadProDutycycle / 100:0.4f}'}")       # queryRadPro return is here always==""
    # msg  = f"Current PWM Setting: freq: {getRadProFreq():0.2f} Hz  duty: {getRadProDuty():5.2f}%"
    # rdprint(defname, msg)

#hv
def getRadProHVparameter():
    """get the parameter of a 1st or 3rd order parabola to fit Freq(Volt)"""

    defname = gd(sys._getframe().f_code.co_name)

    a, b, c, d = g.RadProHVparameter                                   # does this work as a dummy setting?????

    if g.RadProVoltageGeneration == "GLdefault":
        ### take GL function; no custom defined formula

    # option #1 (auto - with either WCH or GEEHY chip)
        ### YELLOW with WCH chip -  FNIRSI GC-01 CH32F103 #R8T6 #401546C10 #WCH
        if "FNIRSI GC-01 (CH32F103" in g.RadProHardwareId:

            ### from run 12.12.24, BACKGROUND radiation level
            ### 4 param fit
        #   a, b, c, d = -1044.49, 6.90631, -0.0134878, 1.09938e-05     # Target: 400V -> Result: 401       Delta: +1
                                                                        # Target: 450V -> Result: 450       Delta:  0
                                                                        # Target: 500V -> Result: 497       Delta: -3
                                                                        # Target: 550V -> Result: 546       Delta: -4
                                                                        # Target: 600V -> Result: 598       Delta: -2

            ### 2 param fit (using 350...600V, r2= 0.992)
            a, b, c, d = -390.309, 1.62782, 0, 0                        # Target: 400V -> Result: 399       Delta: -1
                                                                        # Target: 450V -> Result: 455       Delta: +5
                                                                        # Target: 500V -> Result: 503       Delta: +3
                                                                        # Target: 550V -> Result: 546       Delta: -4
                                                                        # Target: 600V -> Result: 584       Delta: -16
            ### manuelle Korrektur:
            a += 0.8



            ### high CPS is not adequat!
            ### from run 12.12.24, CPS=60 radiation level
            ### 1st order fit,  r2 : 0.991
        #   a, b, c, d = -496.309, 1.93584, 0, 0                        # Target: 400V -> Result: 396       Delta: -4
                                                                        # Target: 450V -> Result: 455       Delta: +5
                                                                        # Target: 500V -> Result: 505       Delta: +5
                                                                        # Target: 550V -> Result: 548       Delta: -2
                                                                        # Target: 600V -> Result: 589       Delta: -11


            ### F: 150 ... 500 Hz
            ### WCH  Freq = -317.174 + 1.52174 * AVoltage
            ### a, b, c, d = -317.174, 1.52174, 0, 0

        ### BLUE with GEEHY chip -  FNIRSI GC-01 (Geehy APM32 #F103RBT6 #NTRN7 D1 #3141     2306
        elif "FNIRSI GC-01 (APM32" in g.RadProHardwareId:
            ### 4 param fit
            a, b,c, d = 6911.97, -42.8945, 0.0909529, 0

            ### 2 param fit; F: 2800 ... 10000 Hz
            ### GEEHY Freq = -10463.2 + 37.8947 * AVoltage
            a, b, c, d = -10463.2, 37.8947, 0, 0


    else:
        ### custom defined formula

        rpcfg = g.RadProVoltageGeneration.split(",")                    # gives 2 or 4 components

        ### option #2 (4 components)
        if len(rpcfg) == 4:
            try:
                a = float(rpcfg[0])
                b = float(rpcfg[1])
                c = float(rpcfg[2])
                d = float(rpcfg[3])
            except Exception as e:
                exceptPrint(e, defname + "RadProVoltageGeneration")

        ### option #3 (2 components)
        elif len(rpcfg) == 2:
            ### Option #3: 'Flo=Vlo,FHi=VHi'

            ### YELLOW: WCH     RadProVoltageGeneration = 150=307,500=537     # Freq = -317.174 + 1.52174 * Volt + 0 * Volt² + 0 * Volt³
            ### BLUE:   GEEHY   RadProVoltageGeneration = 2800=350,10000=540  # Freq = -10463.2 + 37.8947 * Volt + 0 * Volt² + 0 * Volt³
            ###         Blue with about 20 fold higher freq ???? Relevant?????

            f0, v0 = rpcfg[0].split("=")
            f1, v1 = rpcfg[1].split("=")
            try:
                f0 = float(f0)
                v0 = float(v0)
                f1 = float(f1)
                v1 = float(v1)
            except Exception as e:
                exceptPrint(e, defname)

            ydprint(defname, f"f0: {f0}, v0: {v0} --- f1: {f1}  v1: {v1}")
            d = 0
            c = 0
            b = (f1 - f0) / (v1 - v0)
            a = f0 - b * v0

    g.RadProVoltageConfigStr = f"Freq = {a:0.6g} + {b:0.6g} * Volt + {c:0.6g} * Volt² + {d:0.6g} * Volt³"        #

    return [a, b, c, d]


#volt
def setRadProVoltage(NewVoltage):
    """set Anode Voltage in Volt"""
    # on yellow GC1: counts erst ab 308V gemessen!
    # on blue   GC1: counts erst ab 342V gemessen, @: F=2480 Hz, DC=50%

    ###########################################
    def getPWM(Volt):
        """Sets the Pulse Width Modulation by calculating Freq from fitted curve parameters with a fixed Duty cycle of 50%"""

        a, b, c, d = g.RadProHVparameter
        Freq       = ((d * Volt + c) * Volt + b) * Volt + a
        Duty       = 50                                        # Duty Cycle fix @ 50%

        return Freq, Duty
    ##########################################

    defname = gd(sys._getframe().f_code.co_name)

    if g.RadProHardwareId is None: return g.NAN

    g.RadProVoltage                      = NewVoltage
    g.RadProFrequency, g.RadProDutycycle = getPWM(g.RadProVoltage)

    if g.RadProFrequency > 1E5:
        msg = f"Target Frequency {g.RadProFrequency:0.1f} exceeds max limit 100 kHz; Clamping to 100 kHz!"
        g.RadProFrequency = 1E5
        edprint(defname, msg)
        QueuefPrint(msg)

    elif g.RadProFrequency < 1E2:
        msg = f"Target Frequency {g.RadProFrequency:0.1f} is below min limit 100 Hz; Clamping to 100 Hz!"
        g.RadProFrequency = 1E2
        edprint(defname, msg)
        QueuefPrint(msg)

    queryRadPro(f"SET tubeHVFrequency {f'{g.RadProFrequency      :0.2f}'}")     # queryRadPro return is here always: ""
    queryRadPro(f"SET tubeHVDutyCycle {f'{g.RadProDutycycle / 100:0.4f}'}")     # queryRadPro return is here always: ""


#con
def setRadProVoltageControl():
    """Set the voltage control level"""

    defname = gd(sys._getframe().f_code.co_name)

    dprint(defname)
    setIndent(1)

    fbox = QFormLayout()
    fbox.setFieldGrowthPolicy (QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

    Atitle = QLabel("Activate Control:         ")
    Abox   = QCheckBox()
    Abox.setChecked(g.RadProHVControl[0])
    Abox.setTristate (False)
    Abox.setToolTip("Activate Control")
    fbox.addRow(Atitle, Abox)

    Vtitle = QLabel("Control Time Constant:\n(Default: 100=Medium)")
    QVoltL = QLineEdit()
    QVoltL.setToolTip("The Anode-Voltage Control Time Constant (1=VeryFast ... 10=Fast ... 100=Medium ... 1000=Slow)")
    QVoltL.setText(f"{g.RadProHVControl[1]:0.5g}")
    fbox.addRow(Vtitle, QVoltL)

    CFtitle = QLabel("Control Strength: \n(Default: 0.425)")
    CFL = QLineEdit()
    CFL.setToolTip("The Anode-Voltage Control Strength  (0.1 ... 1.0)")
    CFL.setText(f"{g.RadProHVControl[2]:0.5g}")
    fbox.addRow(CFtitle, CFL)

    # Dialog box
    d = QDialog()
    d.setWindowIcon(g.iconGeigerLog)
    d.setFont(g.fontstd)
    d.setWindowTitle("Set RadPro Anode Voltage Control")
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.setMinimumWidth(300)

    # Buttons
    bbox = QDialogButtonBox()
    bbox.setStandardButtons(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok )
    bbox.accepted.connect(lambda: d.done(1))
    bbox.rejected.connect(lambda: d.done(0))

    layoutV = QVBoxLayout(d)
    layoutV.addLayout(fbox)
    layoutV.addWidget(bbox)

    retval = d.exec()
    #print("reval:", retval)

    if retval == 0:
        # ESCAPE key or Cancel Button pressed
        dprint(defname + "Canceling; no changes made")

    else:
        # OK pressed
        QueuefPrint(header("RadPro Device Anode Voltage Control Level"))

        if Abox.isChecked():            g.RadProHVControl[0] = True
        else:                           g.RadProHVControl[0] = False

        Vmsg = f"{'Voltage Control Activation:':29s} {'Yes' if g.RadProHVControl[0] else 'No'}"
        QueuefPrint(Vmsg)
        dprint(defname, Vmsg)

        try:
            value = float(QVoltL.text().strip().replace(",", "."))
        except Exception as e:
            msg = "getting Anode-Voltage control value"
            exceptPrint(e, msg)
            QueuefPrint("FAILURE " + msg)
            value = 0  # --> OFF

        if value < 0:
            msg = f"A negative Speed is not permitted; keeping old value {g.RadProHVControl[1]}"
            QueuefPrint(msg)
            QueueSound("burp")
            dprint(defname, msg)
        else:
            g.RadProHVControl[1] = value
            Vmsg = f"{'Voltage Control Speed:':29s} {g.RadProHVControl[1]:0.6g}"
            QueuefPrint(Vmsg)
            dprint(defname, Vmsg)

        try:
            value = float(CFL.text().strip().replace(",", "."))
        except Exception as e:
            msg = "getting Anode-Voltage Factor value"
            exceptPrint(e, msg)
            QueuefPrint("FAILURE " + msg)
            value = 0.425

        if value <= 0:
            msg = f"A Strength of 0 or negative is not permitted; keeping old value {g.RadProHVControl[2]}"
            QueuefPrint(msg)
            QueueSound("burp")
            dprint(defname, msg)
        else:
            g.RadProHVControl[2] = value
            Vmsg = f"{'Voltage Control Strength:':29s} {g.RadProHVControl[2]:0.6g}"
            QueuefPrint(Vmsg)
            dprint(defname, Vmsg)

    setIndent(0)


#tab
def editRadProScanTab():
    """make the Scan settings"""

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    fbox = QFormLayout()
    fbox.setFieldGrowthPolicy (QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

    # # Select Scan type
    # r20 = QRadioButton("Off")
    # r21 = QRadioButton("Freq")
    # r22 = QRadioButton("Duty")
    # r23 = QRadioButton("Volt")
    # r20.setChecked(True)
    # r21.setChecked(False)
    # r22.setChecked(False)
    # r23.setChecked(False)
    # speakergroup = QButtonGroup()
    # speakergroup.addButton(r20)
    # speakergroup.addButton(r21)
    # speakergroup.addButton(r22)
    # speakergroup.addButton(r23)
    # hbox2 = QHBoxLayout()
    # hbox2.addWidget(r20)
    # hbox2.addWidget(r21)
    # hbox2.addWidget(r22)
    # hbox2.addWidget(r23)
    # hbox2.addStretch()
    # if   g.RadProScanType == 'Off':   r20.setChecked(True)
    # elif g.RadProScanType == 'Freq':  r21.setChecked(True)
    # elif g.RadProScanType == 'Duty':  r22.setChecked(True)
    # elif g.RadProScanType == 'Volt':  r23.setChecked(True)
    # fbox.addRow(QLabel("Scan Type"), hbox2)

    # renew
    QupdateL = QLineEdit()
    QupdateL.setToolTip("Apply one Step Change every Nth log cycle")
    QupdateL.setText(f"{g.RadProScanUpdate:0.5g}")
    fbox.addRow(QLabel("Scan step change every Nth log cycle        N:"), QupdateL)

    # Blank
    # fbox.addRow(QLabel(""), QLabel(""))

    # Initialize tab widget - tabs for:  Off, Freq, Duty, Volt
    tab0 = QWidget()
    tab0.layout = QVBoxLayout()

    tab1 = QWidget()
    tab1.layout = QVBoxLayout()

    tab2 = QWidget()
    tab2.layout = QVBoxLayout()

    tab3 = QWidget()
    tab3.layout = QVBoxLayout()

    # Add tabs
    tabs = QTabWidget()
    # tabs.resize(300,200)
    tabs.addTab(tab0,"Off")
    tabs.addTab(tab1,"Freq")
    tabs.addTab(tab2,"Duty")
    tabs.addTab(tab3,"Volt")


    # Off - Create tab 0
    fboxOff = QFormLayout()
    fboxOff.setFieldGrowthPolicy (QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
    fboxOff.addRow(QLabel("No Scanning; regular use"), QLabel(""))
    tab0.layout.addLayout(fboxOff)
    tab0.setLayout(tab0.layout)


    # Freq - Create tab 1
    fboxFreq = QFormLayout()
    fboxFreq.addRow(QLabel("<b>Frequency</b> Scan (100 Hz ... 100 kHz)"), QLabel(""))

    ftitle1 = QLabel("- Frequency Min [Hz]")
    QfreqL1 = QLineEdit()
    QfreqL1.setToolTip("The PWM Frequency of the HV Generator")
    QfreqL1.setText(f"{g.RadProScanFmin:0.6g}")
    fboxFreq.addRow(ftitle1, QfreqL1)

    ftitle1a = QLabel("- Frequency Max [Hz]")
    QfreqL1a = QLineEdit()
    QfreqL1a.setToolTip("The PWM Frequency of the HV Generator")
    QfreqL1a.setText(f"{g.RadProScanFmax:0.6g}")
    fboxFreq.addRow(ftitle1a, QfreqL1a)

    ftitle1b = QLabel("- Frequency Step [fold] (1.01 ... 1.1)")
    QfreqL1b = QLineEdit()
    QfreqL1b.setToolTip("The change of the PWM Frequency of the HV Generator as factor")
    QfreqL1b.setText(f"{g.RadProScanFstep:0.6g}")
    fboxFreq.addRow(ftitle1b, QfreqL1b)

    dtitle1 = QLabel("- @Duty Cycle [%] (0 ... 100)")
    QdutyL1 = QLineEdit()
    QdutyL1.setToolTip("The PWM Duty Cycle of the HV Generator; on 'auto' a default list will be used in succession.")
    QdutyL1.setText(", ".join(f"{a:0.6g}" for a in g.RadProScanFselect))
    fboxFreq.addRow(dtitle1, QdutyL1)

    tab1.layout.addLayout(fboxFreq)
    tab1.setLayout(tab1.layout)


    # Duty - Create tab 2
    fboxDuty = QFormLayout()
    fboxDuty.addRow(QLabel("<b>Duty</b> Scan (0 ... 100%)"), QLabel(""))

    dtitle2 = QLabel("- Duty Cycle Min [%]")
    QdutyL2 = QLineEdit()
    QdutyL2.setToolTip("The PWM Duty Cycle of the HV Generator")
    QdutyL2.setText(f"{g.RadProScanDmin:0.6g}")
    fboxDuty.addRow(dtitle2, QdutyL2)

    dtitle2a = QLabel("- Duty Cycle Max [%]")
    QdutyL2a = QLineEdit()
    QdutyL2a.setToolTip("The PWM Duty Cycle of the HV Generator")
    QdutyL2a.setText(f"{g.RadProScanDmax:0.6g}")
    fboxDuty.addRow(dtitle2a, QdutyL2a)

    dtitle2b = QLabel("- Duty Cycle Step [%]")
    QdutyL2b = QLineEdit()
    QdutyL2b.setToolTip("The change of the PWM Duty Cycle of the HV Generator in %-Points")
    QdutyL2b.setText(f"{g.RadProScanDstep:0.6g}")
    fboxDuty.addRow(dtitle2b, QdutyL2b)

    ftitle2 = QLabel("- @Frequency [Hz] (100 ... 100 000)")
    QfreqL2 = QLineEdit()
    QfreqL2.setToolTip("The PWM Frequency of the HV Generator; on 'auto' a default list will be used in succession.")
    QfreqL2.setText(", ".join(f"{a:0.6g}" for a in g.RadProScanDselect))
    fboxDuty.addRow(ftitle2, QfreqL2)

    tab2.layout.addLayout(fboxDuty)
    tab2.setLayout(tab2.layout)


    # Volt - Create tab 3
    fboxVolt = QFormLayout()
    fboxVolt.addRow(QLabel("<b>Volt</b> Scan (200 V ... 1200 V)"), QLabel(""))

    vtitle3 = QLabel("- Volt Min [V]")
    QVoltL3 = QLineEdit()
    QVoltL3.setToolTip("The Minimum of the Anode Voltage")
    QVoltL3.setText(f"{g.RadProScanVmin:0.5g}")
    fboxVolt.addRow(vtitle3, QVoltL3)

    vtitle3a = QLabel("- Volt Max [V]")
    QVoltL3a = QLineEdit()
    QVoltL3a.setToolTip("The Maximum of the Anode Voltage")
    QVoltL3a.setText(f"{g.RadProScanVmax:0.5g}")
    fboxVolt.addRow(vtitle3a, QVoltL3a)

    vtitle3b = QLabel("- Volt Step [V]")
    QVoltL3b = QLineEdit()
    QVoltL3b.setToolTip("The change in the Anode Voltage as [V]")
    QVoltL3b.setText(f"{g.RadProScanVstep:0.5g}")
    fboxVolt.addRow(vtitle3b, QVoltL3b)

    tab3.layout.addLayout(fboxVolt)
    tab3.setLayout(tab3.layout)


    # Dialog box
    d = QDialog()
    d.setWindowIcon(g.iconGeigerLog)
    d.setFont(g.fontstd)
    d.setWindowTitle("Set RadPro for Scanning")
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.setMinimumWidth(900)


    # Buttons
    bbox = QDialogButtonBox()
    bbox.setStandardButtons(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok )
    bbox.accepted.connect(lambda: d.done(1))
    bbox.rejected.connect(lambda: d.done(0))

    layoutV = QVBoxLayout(d)
    layoutV.addLayout(fbox)
    layoutV.addWidget(tabs)
    layoutV.addWidget(bbox)

    retval = d.exec()
    #print("reval:", retval)

    if retval == 0:
        # ESCAPE key or Cancel Button pressed
        dprint(defname + "Canceling; no changes made")

    else:
        # OK pressed
        QueuefPrint(header("RadPro Device Scan Settings"))

        # renew interval
        try:    g.RadProScanUpdate = float(QupdateL .text().strip().replace(",", "."))
        except: pass

        # Off - no scan
        if tabs.currentIndex() == 0:
            g.RadProScanType = "Off"

            g.RadProScanUp   = True
            setRadProVoltage(g.RadProVoltageDefault)

            msg = f"Scanning is Off"
            QueuefPrint(msg)
            ydprint(defname, msg)


        # Freq scan
        elif tabs.currentIndex() == 1:
            g.RadProScanType    = "Freq"
            g.RadProScanFmin    = clamp(float(QfreqL1 .text().strip().replace(",", ".")), 100, 100000)   # freq
            g.RadProScanFmax    = clamp(float(QfreqL1a.text().strip().replace(",", ".")), 100, 100000)   # freq
            g.RadProScanFstep   = clamp(float(QfreqL1b.text().strip().replace(",", ".")),  1.01, 1.10)   # freq
            g.RadProScanFindex  = 0

            g.RadProScanFselect = []
            ccc = QdutyL1 .text().strip().split(",")
            for a in ccc:
                try:                    g.RadProScanFselect.append(float(a))
                except Exception as e:  pass

            g.RadProScanFduty = g.RadProScanFselect[0]

            ydprint(defname, "g.RadProScanFselect: ", g.RadProScanFselect)
            msg0 = f"Scanning type:'{g.RadProScanType}'  Range:{g.RadProScanFmin:0.6g}...{g.RadProScanFmax:0.6g} Hz, Step:{g.RadProScanFstep:0.6g} [fold], renew every {g.RadProScanUpdate:0.0f} log cycles"
            msg1 = f"@Dutycycle[%]: {', '.join(f'{a:0.6g}' for a in g.RadProScanFselect)}"
            ydprint(defname, msg0)
            ydprint(defname, msg1)
            QueuefPrint(msg0)
            QueuefPrint(msg1)

            g.RadProFrequency = g.RadProScanFmin
            g.RadProDutycycle = g.RadProScanFduty
            setRadProPWM()


        # Duty scan
        elif tabs.currentIndex() == 2:
            g.RadProScanType    = "Duty"
            g.RadProScanDmin    = clamp(float(QdutyL2 .text().strip().replace(",", ".")), 0.0, 100)         # duty
            g.RadProScanDmax    = clamp(float(QdutyL2a.text().strip().replace(",", ".")), 0.0, 100)         # duty
            g.RadProScanDstep   = clamp(float(QdutyL2b.text().strip().replace(",", ".")), 0.1,  10)         # duty
            g.RadProScanDindex  = 0

            g.RadProScanDselect = []
            ccc = QfreqL2 .text().strip().split(",")
            for a in ccc:
                try:                    g.RadProScanDselect.append(float(a))
                except Exception as e:  pass

            g.RadProScanDfreq = g.RadProScanDselect[0]

            msg0 = f"Scanning type:'{g.RadProScanType}'  Range:{g.RadProScanDmin:0.6g}...{g.RadProScanDmax:0.6g} %, Step:{g.RadProScanDstep:0.6g} %, renew every {g.RadProScanUpdate:0.0f} log cycles"
            msg1 = f"@Freq[Hz]: {', '.join(f'{a:0.6g}' for a in g.RadProScanDselect)}"
            ydprint(defname, msg0)
            ydprint(defname, msg1)
            QueuefPrint(msg0)
            QueuefPrint(msg1)

            g.RadProFrequency = g.RadProScanDfreq
            g.RadProDutycycle = g.RadProScanDmin
            setRadProPWM()


        # Volt scan
        elif tabs.currentIndex() == 3:
            g.RadProScanType  = "Volt"
            g.RadProScanVmin  = clamp(float(QVoltL3 .text().strip().replace(",", ".")), 100, 100000)   # freq
            g.RadProScanVmax  = clamp(float(QVoltL3a.text().strip().replace(",", ".")), 100, 100000)   # freq
            g.RadProScanVstep = clamp(float(QVoltL3b.text().strip().replace(",", ".")), 0.1, 100)      # freq

            msg = f"Scanning type:'{g.RadProScanType}', Range:{g.RadProScanVmin:0.6g}...{g.RadProScanVmax:0.6g} V, Step:{g.RadProScanVstep:0.6g} V, renew every {g.RadProScanUpdate:0.0f} log cycles"
            ydprint(defname, msg)
            QueuefPrint(msg)

            g.RadProScanUp   = True
            setRadProVoltage(g.RadProScanVmin)

    setIndent(0)


def createBinary(full=True):
    """Printout of History binary data"""

    defname = gd(sys._getframe().f_code.co_name)

    if full: addh = ""          # all lines
    else:    addh = " Excerpt"  # excerpt only
    fprint(header("Show History Binary Data in Human Readable Form" + addh))
    fprint("from: {}\n".format(g.hisDBPath))

    if g.hisConn is None:
        g.exgg.showStatusMessage("No data available")
        return

    setBusyCursor()

    import gsup_sql
    hist    = gsup_sql.DB_readBinblob(g.hisConn)
    # dprint(defname, "hist:", hist)
    if hist is None:
        efprint("No binary data found in this database")
        return

    slhist      = hist.decode("ASCII").split(";")
    lenslhist   = len(slhist)
    # fprint(f"lenhist: {lenslhist}")
    for i, rec in enumerate(slhist):
        if full:
            fprint(f"index: {i}  rec: {rec}")
        else:
            if (i < 10) or (i > (lenslhist - 10)):  fprint(f"index: {i}  rec: {rec}")
            if i == 10:                             fprint("...")

    setNormalCursor()


def saveBinary():
    """Save the Binary data to a *.bin file"""

    defname = gd(sys._getframe().f_code.co_name)

    fprint(header("Save History Binary Data to File"))
    fprint("from: {}\n".format(g.hisDBPath))

    if g.hisConn is None:
        g.exgg.showStatusMessage("No data available")
        return

    import gsup_sql
    hist    = gsup_sql.DB_readBinblob(g.hisConn)
    # dprint(defname, "hist:", hist)
    if hist is None:
        efprint("No binary data found in this database")
        return

    newpath = g.hisDBPath + ".bin"
    writeBinaryFile(newpath, hist)
    fprint("saved as file: " + newpath)


def showBinaryByteCount():
    """Show the number of bytes in the binary data"""

    defname = gd(sys._getframe().f_code.co_name)

    fprint(header("Show History Binary Bytecount"))
    fprint("from: {}\n".format(g.hisDBPath))

    if g.hisConn is None:
        g.exgg.showStatusMessage("No data available")
        return

    import gsup_sql
    hist    = gsup_sql.DB_readBinblob(g.hisConn)
    # dprint(defname, "hist:", hist)
    if hist is None:
        efprint("No binary data found in this database")
        return

    fprint(f"ByteCount: {len(hist):,d} bytes")


def cleanupRadPro(ctype = "Dummy", message=""):
    """Reset input buffer"""

    defname = gd(sys._getframe().f_code.co_name)
    # dprint(defname, message)

    returnmsg = f"{defname} Serial Input Buffer of port '{g.RadProPort}'  was reset"

    with serial.Serial( port          = g.RadProPort,
                        baudrate      = g.RadProBaud,
                        timeout       = g.RadProTimeoutR,
                        write_timeout = g.RadProTimeoutW,
                      ) as RPser:
        # write
        while RPser.in_waiting > 0:
            try:
                RPser.reset_input_buffer()
            except Exception as e:
                msg = f"FAILURE writing 'reset_input_buffer' to serial port '{g.RadProPort}'"
                exceptPrint(e, defname + msg)
                returnmsg = msg
###testing
        rstart = time.time()
        RPser.write(b"\r\n")            # scheint zu einen RadPro Reset zu führen!!!
        while True:
            time.sleep(0.02)
            RPser.read(1)
            if RPser.in_waiting == 0: break

        rdur = 1e3 * (time.time() - rstart)
        cdprint(defname, f"Pseudo-Reset Dur: {rdur:0.3f} ms")  # e.g. 141.354 ms
###endtesting

    return returnmsg


def runRadProCommand():
    """Run a RadPro command like in a terminal"""

    defname = gd(sys._getframe().f_code.co_name)
    dprint(defname)
    setIndent(1)

    fbox = QFormLayout()
    fbox.setFieldGrowthPolicy (QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)

    Rtitle = QLabel("RadPro Command:")

    RCmnd = QLineEdit()
    RCmnd.setToolTip("The RadPro Command, like: GET deviceTime")
    RCmnd.setText(f"{g.RadProLastCmnd}")
    fbox.addRow(Rtitle, RCmnd)

    timelabel = QLabel(f"{int(time.time())}")
    timelabel.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    fbox.addRow(QLabel("Current TimeStamp:"), timelabel)

    # Dialog box
    d = QDialog()
    d.setWindowIcon(g.iconGeigerLog)
    d.setFont(g.fontstd)
    d.setWindowTitle("Run RadPro Command")
    d.setWindowModality(Qt.WindowModality.WindowModal)
    d.setMinimumWidth(500)

    # Buttons
    bbox = QDialogButtonBox()
    bbox.setStandardButtons(QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok )
    bbox.accepted.connect(lambda: d.done(1))
    bbox.rejected.connect(lambda: d.done(0))

    layoutV = QVBoxLayout(d)
    layoutV.addLayout(fbox)
    layoutV.addWidget(bbox)

    retval = d.exec()
    # dprint("reval:", retval)

    if retval == 0:
        # ESCAPE key or Cancel Button pressed
        dprint(defname, "Canceling; no changes made")
    else:
        # OK pressed
        setBusyCursor()
        QueuefPrint(header("Run RadPro Command"))
        cmd = RCmnd.text()
        g.RadProLastCmnd = cmd
        QueuefPrint(f"Running Command: '{cmd}'")
        qresp = queryRadPro(cmd)
        for i, line in enumerate(qresp.split(";")):
            QueuefPrint(f"{i:<5d}:  {line}")

    setIndent(0)
    setNormalCursor()
