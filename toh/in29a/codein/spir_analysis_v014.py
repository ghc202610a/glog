#! /usr/bin/env python3

"""
Made for self-use / educational use / referencing & annotations about the code & the educational / practical aspects of it for I/O & data processing of the data it
is intended to proceess.  This is not intended for distribution to any non-self entity.  The cited / annotated code is GPL-3 free from e.g. the below upstream developer.
GeigerLog 2.2pre08 — official SourceForge ZIP (https://sourceforge.net/p/geigerlog/discussion/devel2/thread/45f3846467/
"""

"""
gdev_gmc_hist.py - GeigerLog commands to read and parse the history data from Geiger
counter device or from file and create database.
"""

import sys
import os
import time
import datetime as dt
import json
import csv
#import sqlite3

import g
import re
import local_code
import hashutils


defname=""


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

# GMC Downloads:
# GMC-800Re1.18         :   Bytes: 2,097,152 Rates: kBytes/sec:   9.9,  1.5x   Records=1,961,452, Time Span=22.66 days  -CPS, save every second

__author__          = "ullix"
__copyright__       = "Copyright 2016 - 2026"
__credits__         = ["Phil Gillaspy"]
__license__         = "GPL3"

# credits:
# device command coding taken from:
# Phil Gillaspy, https://sourceforge.net/projects/gqgmc/
# and document 'GQ-RFC1201.txt'
# (GQ-RFC1201,GQ Geiger Counter Communication Protocol, Ver 1.40 Jan-2015)

#from gsup_utils   import *                  # all utilities

#import gsup_sql                             # database handling
#import gdev_gmc                             # getGMC_SPIR & getExtrabyte are used here



#----------------------------------------------------------------------

def sync():
        os.sync()
#

#----------------------------------------------------------------------

def  sha_file( file_name : str, digest_name : str ):
        result = hashutils.get_file_hexdigest( file_name, digest_name )
        print( f"{result}  {file_name}" )
        return [ file_name, result ]
#

def  sha_file_write( file_name : str, digest_name : str ):
        result = hashutils.sha_file_write( file_name, digest_name )
        return result
#

#----------------------------------------------------------------------

def uSv_per_h_gmc800( cpm : float ):
        num_uSv_h_value = float(14.00)
        den_cpm_value   = float(1538.0)
        scale_cpm_to_uSv_per_hour = (num_uSv_h_value / den_cpm_value)
        uSv_per_h = (cpm * scale_cpm_to_uSv_per_hour)
        return float(uSv_per_h)
#

#----------------------------------------------------------------------


def fprint(*args, error="", errsound=False):
    return
#

def dprint(a,b):
        return
#

#----------------------------------------------------------------------

def log_history( binFilePath : str, time_now_localtime_epoch_start ):

        #     # create the data for the database
        #     # Index, DateTime, CPM, CPS, CPM1st, CPS1st, CPM2nd, CPS2nd,  Temp, Press, Humid, RMCPM
        #     datalist     = [None] * (g.datacolsDefault + 2) # 13 x None
        #     datalist[0]  = i
        #     datalist[1]  = cpmtime
        #     datalist[2]  = "0 hours"

        #g.HistoryDataList.append (datalist)
        #g.HistoryParseList.append([i, parsecomment + savetext])

        sha512_file_spir = sha_file( binFilePath, "sha512" )

        hpl_len         = len(g.HistoryParseList)
        hcl_len         = len(g.HistoryCommentList)
        hdl_len         = len(g.HistoryDataList)
        #
        print()
        print()
        print()
        print()
        print( f"hpl_len: {hpl_len}, hcl_len: {hcl_len}, hdl_len: {hdl_len}" )
        print()
        print()
        #
        field_letime_s  = "letime_s"
        field_uSv_per_h = "uSv_per_h"
        field_n                 = "n"
        field_i                 = "i"
        field_date_time = "date_time"
        field_cpm               = "cpm"
        field_cps               = "cps"
        field_spir_sha512hex = "spir_sha512hex"
        field_spir_file_name = "spir_file_name"
    #
        csv_field_names =  [field_letime_s, field_uSv_per_h, field_n, field_i, field_date_time, field_cpm, field_cps, field_spir_sha512hex, field_spir_file_name ]
        #
        print( f"{csv_field_names}, {type(csv_field_names)}" )
        #
        csv_file_dir = f"analysis_out/derived/{time_now_localtime_epoch_start}"
        csv_file_name =  f"{csv_file_dir}/{time_now_localtime_epoch_start}_gmc800_spir_data.csv"
        csv_file_name_zst =  f"{csv_file_name}.zst"
        rc_mkdir = True
        try:
                os.makedirs( csv_file_dir, mode=0o755, exist_ok=False )
        except:
                rc_mkdir = False
        #
        if rc_mkdir != True:
                print( f"ERROR: creating directory: {csv_file_dir}" )
                return -1
        #
        # newline='' in text mode
        with open( csv_file_name, "x+", newline='' ) as f_csv:
                #
                csv_dictwriter = csv.DictWriter( f_csv, csv_field_names )
                #csv_writer = csv.writer( f_csv )
                #csv_writer.writerow( csv_field_names )
                #csv_dictwriter.writeheader( f"{field_letime_s},{field_n},{field_i},{field_date_time},{field_cpm},{field_cps}" )
                csv_dictwriter.writeheader()
                #
                # Write CSV row 2 (after the header row)
                # Output empty field values except for
                # the SPIR file SHA512 hex digest and 
                # the SPIR input file's path+name string
                # fields populated.
                dict_row1 = {
                        field_letime_s: "",
                        field_uSv_per_h: "",
                        field_n: "",
                        field_i: "",
                        field_date_time: "",
                        field_cpm: "",
                        field_cps: "",
                        field_spir_sha512hex: str(sha512_file_spir[1]),
                        field_spir_file_name: str(binFilePath),
                }
                print(f"{dict_row1}")
                csv_dictwriter.writerow( dict_row1 )
                #
                for n in range(hdl_len):
                        #
                        d = g.HistoryDataList[n]
                        #
                        datalist_index_field_date_time = 1
                        #
                        # The device clock was not set to 'fall back' to keep monotonicity wrt. previous logs.
                        time_offset_s_to_adjust_for_counter_clock_offset = -3600
                        #
                        row_local_epoch_time_s = (
                                int(local_code.localtime_get_epoch_time_from_strftime_string( d[ datalist_index_field_date_time ] ))
                                + time_offset_s_to_adjust_for_counter_clock_offset )
                        #
                        v_letime_s                      = row_local_epoch_time_s
                        v_n                 = n
                        v_i                                     = d[0]
                        v_date_time             = d[ datalist_index_field_date_time ]   # YY-MM-DD HH:MM:SS
                        v_cpm               = d[2]
                        v_cps               = d[3]
                        v_cpm_t1            = d[4]
                        v_cps_t1            = d[5]
                        v_cpm_t2            = d[6]
                        v_cps_t2            = d[7]
                        v_temp              = d[8]
                        v_pres              = d[9]
                        v_humid             = d[10]
                        v_rmcpm             = d[11]
                        v_spir_sha512hex        = ""
                        v_spir_file_name        = ""
                        #
                        v_uSv_per_h                     = f"{uSv_per_h_gmc800(float(v_cpm)):3.2f}"
                        #
                        dict_row        = {
                                field_letime_s: int(v_letime_s),
                                field_uSv_per_h: str(v_uSv_per_h),
                                field_n: int(v_n),
                                field_i: int(v_i),
                                field_date_time: str(v_date_time),
                                field_cpm: int(v_cpm),
                                field_cps: int(v_cps),
                                field_spir_sha512hex: v_spir_sha512hex,
                                field_spir_file_name: v_spir_file_name,
                        }
                        #print( f"{dict_row}, {type(dict_row)}" )
                        #"v_cpm_t1":        v_cpm_t1,
                        #"v_cps_t1":        v_cps_t1,
                        #"v_cpm_t2":        v_cpm_t2,
                        #"v_cps_t2":        v_cps_t2,
                        #"v_temp":        v_temp,
                        #"v_humid":        v_humid,
                        #"v_rmcpm":        v_rmcpm,
                        #
                        csv_dictwriter.writerow( dict_row )
                        #list_row       = [ int(v_letime_s), int(v_n), int(v_i), str(v_date_time), int(v_cpm), int(v_cps) ]
                        #list_row       = [ str(v_letime_s), str(v_n), str(v_i), str(v_date_time), str(v_cpm), str(v_cps) ]
                        #print( f"{list_row}, {type(list_row)}" )
                        #csv_writer.writerow( list_row )
                #
        # end of csv dict writer scope / operation.
        #
        sync()
        #
        sha512_file_csv = sha_file_write( csv_file_name, "sha512" )
        print( f"*** SUCCESS: created CSV \"{csv_file_name}\" {sha512_file_csv}" )
        #
        rc_zstd = os.spawnlp( os.P_WAIT, "zstd", "--rm", str(csv_file_name), "-o", csv_file_name_zst )
        rc = 0
        if rc_zstd == 0:
                sha512_file_csv_zstd = sha_file_write( csv_file_name_zst, "sha512" )
                print( f"*** SUCCESS: compressed \"{csv_file_name}\" to \"{csv_file_name_zst}\" {sha512_file_csv_zstd}" )
        else:
                print( f"ERROR {rc_zstd}: compressing \"{csv_file_name}\" to \"{csv_file_name_zst}\" " )
                rc = -1
        #
        sync()
        #
        print()
        print()
        print()
        return rc
#

#----------------------------------------------------------------------


#!!! May not be needed but can be interesting for referential use of misc.
# * readBinaryFile(g.binFilePath):
#   Irrelevant; just reads into hist[] --
#
# parse HIST data
#    g.HistoryDataList      = []
#    g.HistoryParseList     = []
#    g.HistoryCommentList   = []
#
# Parsing binary data
# * very relevant for parsing and the data structure of how the records / data / metadata are able to be ascertained & correlated
#    parseGMC_HIST(hist)
#
#
#
def makeGMC_History( binFilePath : str ):
    """make the History by reading data from file,
    parse them, sort them by date&time, and write into files"""

    time_now_localtime_epoch_start = int(time.time())
    print( f"*** Processing start of GMC-800 2.01 FLASH input file (now {time_now_localtime_epoch_start}): {binFilePath}" )

    sourceHist = "Binary File"

    #
    # get binary HIST data - from file
    #
    #if sourceHist == "Binary File":
    #hist    = readBinaryFile(g.binFilePath)                     # return complete file as bytes
    with open( binFilePath, "rb" ) as f:
        hist = f.read()
    #
    if b"ERROR" in hist[:6]: # hist contains error message
        error = -1
        return (error, "ERROR: Cannot Make History: " + hist)
    #
    if hist[0:11] == b"DataOrigin:":
        hist = hist[128:]
    #
    ### end if   sourceHist== #################################################

    #showHistDetails(hist)

    # parse HIST data
    g.HistoryDataList      = []
    g.HistoryParseList     = []
    g.HistoryCommentList   = []


    # Parsing binary data

    parseGMC_HIST(hist)

    #!!! write to database
    #gsup_sql.DB_insertBin           (g.hisConn, hist)
    #
    #gsup_sql.DB_insertComments      (g.hisConn, g.HistoryCommentList)
    #gsup_sql.DB_insertData          (g.hisConn, g.HistoryDataList)
    #gsup_sql.DB_insertParse         (g.hisConn, g.HistoryParseList)

    rc_log = log_history( binFilePath, time_now_localtime_epoch_start )

    #showHistDetails(hist)

    print()
    print()
    print()

    time_now_localtime_epoch_end = int(time.time())
    time_delta_s = (time_now_localtime_epoch_end - time_now_localtime_epoch_start)
    if rc_log == 0:
        print( f"*** SUCCESS, exiting: Processing end of GMC-800 2.01 FLASH input file (now {time_now_localtime_epoch_end}; delta_s {time_delta_s} ): {binFilePath}" )
    else:
        print( f"*** ERROR, exiting: Processing end of GMC-800 2.01 FLASH input file (now {time_now_localtime_epoch_end}; delta_s {time_delta_s} ): {binFilePath}" )
    #
    return (rc_log, "")
#

#----------------------------------------------------------------------
#!!! May not be needed but can be interesting for referential use of "hist".


def showHistDetails(hist=False):
    """prints byte count info to the NotePad, either on a hist given in the call
    parameter, or by reading the database"""

    print("showHistDetails: hist:", hist)

    histlen     = len(hist)                  # Total length; could be any length e.g. when read from file
    histFF      = hist.count(b'\xFF')        # total count of FF bytes
    histAA      = hist.count(b'\xAA')        # total count of AA bytes

    histRC      = hist.rstrip(b'\xFF')       # after right-clip FF (removal of all trailing 0xff)
    histRClen   = len(histRC)                # total byte count
    histRCFF    = histRC.count(b'\xFF')      # total count of FF in right-clipped data

    fpformat = "{:40s} {} Bytes"
    #fprint(fpformat.format("Binary data total byte count:"              , histlen))
    print( f"Binary data total byte count:              {histlen}" )

    #fprint(fpformat.format("Count of data bytes - w/o trailing 0xFF:"   , histRClen))
    print( f"Count of data bytes - w/o trailing 0xFF:   {histRClen}" )

    #fprint(fpformat.format("Count of 0xAA bytes - @TimeTags:"           , histAA))
    print( f"Count of 0xAA bytes - @TimeTags:           {histAA}" )

    #fprint(fpformat.format("Count of 0xFF bytes - Total:"               , histFF))
    print( f"Count of 0xFF bytes - Total:               {histFF}" )

    #fprint(fpformat.format("Count of 0xFF bytes - Trailing:"            , histlen - histRClen))
    print( f"Count of 0xFF bytes - Trailing:            {histlen - histRClen}" )

    #fprint(fpformat.format("Count of 0xFF bytes - Within data:"         , histRCFF))
    print( f"Count of 0xFF bytes - Within data:          {histRCFF}" )

#

#----------------------------------------------------------------------


def parseGMC_HIST(hist):
    """Parse history hist"""

    global histCPSCum, tubeSelected

    ###defname = gd(sys._getframe().f_code.co_name)

    i               = 0     # counter for starting point byte number
    first           = 0     # byte index of first occurence of datetimetag
    cpms            = 0     # counter for CPMs read, so time can be adjusted
    cpxValid        = 1     # for CPM data = 1, for CPS data = 60 (all is recorded as CPM!)
    tubeSelected    = 0     # the tube(s) selected for measurements: 00 = both, 1 = tube1, and 2 is tube2.

    # search for first occurence of a DateTime tag
    # must include re.DOTALL, otherwise a \x0a as in time 10h20:30 will
    # be considered as newline characters and ignored!
    DateTimeTag      = re.compile(b"\x55\xaa\x00......\x55\xaa[\x00\x01\x02\x03]", re.DOTALL)

    DateTimeTagList  = DateTimeTag.finditer(hist)
    for dtt in DateTimeTagList:
        first = dtt.start()
        break

    i = first                       # the new start point for the parse
    dprint(defname, "byte index of first DateTime tag: {}".format(first))

    hist = hist + hist[:i]          # concat with the part missed due to overflow

    hist = hist.rstrip(b'\xff')     # right-clip FF (removal of all trailing 0xff)
    rec  = list(hist)               # convert string to list of int
    lh   = len(rec)

    histCPSCum          = [0] * 60  # cumulative values of CPS; initial set = all zero

    CPSmode             = True      # history saving mode is CPS by default

    # NOTE: ###################################################################
    # After reading the DateTime tag the next real count is assumed to come at
    # the time of the DateTime tag. That is why the cpms   += 1 command comes
    # as last command for each condition
    # may not be true; CPM save every minute seems to be off by ~30sec!

    # if a timestamp cannot be read, GL crashes because "rectimestamp referenced before assignment".
    # This is just to avoid it.
    # same problem with the others following; all serve as dummy defaults
    rectimestamp = 0        #1646564334=6.3.22  # number here has no impact on hist data
    savetext     = "Dummy"
    saveinterval = 1
    cpxValid     = 1
    CPSmode      = True
    cpms         = 1

#    while i < lh - 3:  # if tag is ASCII bytes there will be a call of the 3rd byte
#                       # ???? what about 3 and 4 byte records???
    while i < lh:       #  range is: 0, 1, 2, ..., lh - 1

        r = rec[i]
        if r == 0x55:
            if rec[i+1] == 0xaa:
                if rec[i+2] == 0:   # timestamp coming
                    ### testing
                    # clockisdead = True
                    ###
                    if not g.GMC_ClockIsDead:
                        YY = rec[i+ 3]
                        MM = rec[i+ 4]
                        DD = rec[i+ 5]
                        hh = rec[i+ 6]
                        mm = rec[i+ 7]
                        ss = rec[i+ 8]
                        #    rec[i+ 9] = 0x55 end marker bytes; always fixed
                        #    rec[i+10] = 0xAA (actually unnecessary since length is fixed too)
                        rectime = "20{:02d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format( YY, MM, DD, hh, mm, ss)
                        rectimestamp = datestr2num(rectime)

                        dd = rec[i+11]   # saving tag
                        if   dd == 0:
                            savetext      = "history saving off"
                            saveinterval = 0
                            cpxValid     = 1
                            CPSmode      = True         # though there won't be any data
                            cpms         = 0

                        elif dd == 1:
                            savetext     = "CPS, save every second"
                            saveinterval = 1
                            cpxValid     = 1
                            CPSmode      = True
                            cpms         = 1

                        elif dd == 2:
                            # it looks like there is a ~30sec delay before the new
                            # timing loop sets in. NOT taken into account!
                            savetext     = "CPM, save every minute"
                            saveinterval = 60
                            cpxValid     = 1
                            CPSmode      = False
                            cpms         = 0

                        elif dd == 3:
                            # after changing to hourly saving the next value is saved an hour later
                            # so cpms must be set to plus 1!
                            savetext     = "CPM, save every hour as hourly average"
                            saveinterval = 3600
                            cpxValid     = 1
                            CPSmode      = False
                            cpms         = 1

                        elif dd == 4:
                            # save only if exceeding threshold
                            savetext     = "CPS, save every second if exceeding threshold"
                            saveinterval = 1
                            cpxValid     = 1
                            CPSmode      = True
                            cpms         = 1

                        elif dd == 5:
                            # save only if exceeding threshold
                            savetext     = "CPM, save every minute if exceeding threshold"
                            saveinterval = 60
                            cpxValid     = 1
                            CPSmode      = False
                            cpms         = 0

                        else:
                            # ooops. you were not supposed to be here
                            savetext     = "ERROR: FALSE READING OF HISTORY SAVE-INTERVALL = {:3d} (allowed is: 0,1,2,3,4,5)".format(dd)
                            dprint(defname, savetext)
                            saveinterval = 0        # do NOT advance the time
                            cpxValid     = -1       # make all counts negative to mark illegitimate data
                            CPSmode      = True     # just to define the mode
                            cpms         = 0

                        rs     = "#{:5d}, {:19s}, DateTime Stamp; Type:'{:}', Interval:{:} sec".format(i, rectime, savetext, saveinterval)
                        dbtype = "DateTime Stamp; Type:'{:}', Interval:{:} sec".format(savetext, saveinterval)
                        parseCommentAdder(i, rectime, dbtype)

                    i   += 12

                elif rec[i+2] == 1: #double data byte coming
                    # user https://sourceforge.net/u/ckuethe/profile/send_message at sourceforge
                    # observed a bug and suggested these changes. He never answered my questions
                    # on what actually happened, like were all subsequent readings wrong?
                    # was it a reading error or a firmware error?
                    #~try:
                        #~msb = rec[i+3]
                        #~lsb = rec[i+4]
                    #~except IndexError:
                        #~pass

                    msb     = rec[i+3]
                    lsb     = rec[i+4]
                    cpx     = msb * 256 + lsb
                    if CPSmode: cpx = cpx & 0x3fff # count rate limit CPS = 14bit!
                    cpx     = cpx * cpxValid

                    parsecomment = "---double data bytes---"
                    parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext)

                    i      += 5
                    cpms   += 1

                elif rec[i+2] == 5: # tube selection: 55 AA 05 followed with tube ID, and 00 = both, 1 = tube1, and 2 is tube2
                    tubeSelected = rec[i+3]

                    rs     = "#{:5d}, {:19s}, Tube Selected is:{:}  [0=both, 1=tube1, 2=tube2]".format(i, rectime, tubeSelected)
                    dbtype = "Tube Selected is:{:}  [0=both, 1=tube1, 2=tube2]".format(tubeSelected)
                    parseCommentAdder(i, rectime, dbtype)

                    i      += 4
                    cpms   = 0

                    #print("rs:", rs)


                # the following is the consequence of the highly unprofessionall
                # mess created by GQ by redefining the definition of the meaning
                # of the coding:  in some firmware (likely 1.18 and 1.21 for
                # 500+ counters) different association.
                # Claimed to be changed "soon", yet leaves a permanent problem
                #
                # http://www.gqelectronicsllc.com/forum/topic.asp?TOPIC_ID=5331   Reply #50, 21.8.2016
                # Quote:
                #   Sorry, the fix is not out yet. The current official firmware still has
                #   55 AA 00: timestamp
                #   55 AA 01: double data byte
                #   55 AA 02: triple data byte          # but see below for workaround to GQmess!
                #   55 AA 03: quadruple data byte       # but see below for workaround to GQmess!
                #   55 AA 04: Note/Location text        # but see below for workaround to GQmess!
                #   55 AA 05: tube selection
                #   55 AA xx: anything else not used
                #   for 500 and 600+
                # End Quote

                elif rec[i+2] >= 6: # should NEVER be found as it is not used (currently)!
                    cpxValid = -1
                    cpx      = rec[i+3] * cpxValid

                    parsecomment = "---invalid qualifier for 0x55 0xAA sequence: '0x{:02X}' ---".format(rec[i+2])
                    parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext)

                    i      += 1
                    cpms   += 1

                else:
                    # workaround for the mess created by GQ
                    # g.GMC_locationBug: default: "GMC-500+Re 1.18", "GMC-500+Re 1.21"
                    if g.GMC_DeviceDetected in g.GMC_locationBug:
                        histMess = {"ASCII" : 4,
                                    "Triple": 2,
                                    "Quad"  : 3,
                                   }
                    else: # 300 series and else
                        histMess = {"ASCII" : 2,
                                    "Triple": 3,
                                    "Quad"  : 4,
                                   }

                    if  rec[i+2] == histMess["ASCII"]: #ascii bytes coming
                        cpmtime = dt.datetime.fromtimestamp(rectimestamp + cpms * saveinterval).strftime('%Y-%m-%d %H:%M:%S')
                        count   = rec[i+3]
                        #print("i:", i, "count:", count)

                        if (i + 3 + count) <= lh:
                            asc     = ""
                            for c in range(0, count):
                                asc += chr(rec[i + 4 + c])
                            rs      = "#{:5d}, {:19s}, Note/Location: '{}' ({:d} Bytes) ".format(i, cpmtime, asc, count)
                            dbtype  = "Note/Location: '{}' ({:d} Bytes) ".format(asc, count)
                        else:
                            rs      = "#{:5d} ,{:19s}, Note/Location: '{}' (expected {:d} Bytes, got only {}) ".format(i, cpmtime, "ERROR: not enough data in History", count, lh - i - 3)
                            dbtype  = "Note/Location: '{}' (expected {:d} Bytes, got only {}) ".format("ERROR: not enough data in History", count, lh - i - 3)
                        parseCommentAdder(i, cpmtime, dbtype)

                        i      += count + 4

                    elif rec[i+2] == histMess["Triple"]: #triple data byte coming
                        msb     = rec[i+3]
                        isb     = rec[i+4]
                        lsb     = rec[i+5]
                        cpx     = (msb * 256 + isb) * 256 + lsb
                        cpx     = cpx * cpxValid

                        parsecomment = "---triple data bytes---"
                        parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext)

                        i      += 6
                        cpms   += 1

                    elif rec[i+2] == histMess["Quad"]: #quadruple data byte coming
                        msb     = rec[i+3]
                        isb     = rec[i+4]
                        isb0    = rec[i+5]
                        lsb     = rec[i+6]
                        cpx     = ((msb * 256 + isb) * 256 + isb0) * 256 + lsb
                        cpx     = cpx * cpxValid

                        parsecomment = "---quadruple data bytes---"
                        parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext)

                        i      += 7
                        cpms   += 1

            else: #0x55 is genuine cpm, no tag code
                cpx     = r * cpxValid

                parsecomment = "---0x55 is genuine, no tag code---"
                parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext)

                i      += 1
                cpms   += 1

        elif r == 0xff: # real count or 'empty' value?
            if g.keepFF:
                cpx     = r * cpxValid

                parsecomment = "---real count or 'empty' value?---"
                parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext)
                cpms   += 1
            i += 1

        else:
            cpx     = r * cpxValid

            parsecomment = "---single digit---"
            parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext)
            i      += 1
            cpms   += 1
        #
    #
#

#----------------------------------------------------------------------


# code for julianday w/o localtime
def parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext):
    """Add the parse results to the *.his list and commented *.his.parse list"""

    global histCPSCum, tubeSelected

    cpxValid = 1
    cpmtime  = dt.datetime.fromtimestamp(rectimestamp + cpms * saveinterval).strftime('%Y-%m-%d %H:%M:%S')

    if CPSmode: # measurement is CPS
        histCPSCum.append(cpx)          # add new data as 61st element (= #60)
        histCPSCum  = histCPSCum[1:]    # ignore element #0, get only 1...60
        cpm         = sum(histCPSCum)

    else: # CPM mode
        histCPSCum  = [0] * 60

    # create the data for the database
    # Index, DateTime, CPM, CPS, CPM1st, CPS1st, CPM2nd, CPS2nd,  Temp, Press, Humid, RMCPM
    datalist     = [None] * (g.datacolsDefault + 1) # (13 + 1) x None; DateTime plus 12 vars => 13, plus index => 14
    datalist[0]  = i
    datalist[1]  = cpmtime

    if   tubeSelected == 0: pointer = 2
    elif tubeSelected == 1: pointer = 4
    elif tubeSelected == 2: pointer = 6
    else:
        #efprint("ERROR: detected tubeSelected={}, but only 0,1,2 is permitted".format(tubeSelected))
        pointer  = 2
        cpxValid = -1

    if CPSmode: # CPS mode
        datalist[pointer]       = int(cpm) * cpxValid
        datalist[pointer + 1]   = cpx * cpxValid
    else:        # CPM mode
        datalist[pointer]       = cpx * cpxValid

    g.HistoryDataList.append (datalist)
    g.HistoryParseList.append([i, parsecomment + savetext])
#


# code for julianday with localtime
# def xxxparseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext):
#     """Add the parse results to the *.his list and commented *.his.parse list"""

#     global histCPSCum, tubeSelected

#     cpxValid = 1
#     cpmtime  = dt.datetime.fromtimestamp(rectimestamp + cpms * saveinterval).strftime('%Y-%m-%d %H:%M:%S')

#     if CPSmode: # measurement is CPS
#         histCPSCum.append(cpx)          # add new data as 61st element (= #60)
#         histCPSCum  = histCPSCum[1:]    # ignore element #0, get only 1...60
#         cpm         = sum(histCPSCum)

#     else: # CPM mode
#         histCPSCum  = [0] * 60

#     # create the data for the database
#     # Index, DateTime, CPM, CPS, CPM1st, CPS1st, CPM2nd, CPS2nd,  Temp, Press, Humid, RMCPM
#     datalist     = [None] * (g.datacolsDefault + 2) # 13 x None
#     datalist[0]  = i
#     datalist[1]  = cpmtime
#     datalist[2]  = "0 hours"

#     if   tubeSelected == 0: pointer = 3
#     elif tubeSelected == 1: pointer = 5
#     elif tubeSelected == 2: pointer = 7
#     else:
#         efprint("ERROR: detected tubeSelected={}, but only 0,1,2 is permitted".format(tubeSelected))
#         pointer  = 3
#         cpxValid = -1

#     if CPSmode: # CPS mode
#         datalist[pointer]       = int(cpm) * cpxValid
#         datalist[pointer + 1]   = cpx * cpxValid
#     else:        # CPM mode
#         datalist[pointer]       = cpx * cpxValid

#     g.HistoryDataList.append (datalist)
#     g.HistoryParseList.append([i, parsecomment + savetext])


#----------------------------------------------------------------------


def parseCommentAdder(i, rectime, dbtype):

    datalist     = [None] * 3   # 3 x None
    datalist[0]  = i            # byte index
    datalist[1]  = rectime      # DateTime
    datalist[2]  = dbtype       # DateTime Stamp Info
    #print("#{:5d}, {:19s}, {:}".format(i, rectime, dbtype))
#

#
#----------------------------------------------------------------------
# rectime = "20{:02d}-{:02d}-{:02d} {:02d}:{:02d}:{:02d}".format( YY, MM, DD, hh, mm, ss)
# rectimestamp = datestr2num(rectime)
# def datestr2num(string_date):
#    """convert a DateTime string in the form YYYY-MM-DD HH:MM:SS to a Unix timestamp in sec"""
#
def datestr2num(string_date):
        """convert a DateTime string in the form YYYY-MM-DD HH:MM:SS to a Unix timestamp in sec"""

        try:
                dtn = time.mktime(dt.datetime.strptime(string_date, "%Y-%m-%d %H:%M:%S").timetuple())
        except Exception as e:
                #exceptPrint(e, f"converting ms time stamp: {string_date}")
                dtn = g.NAN
        return dtn
#
#
# mktime(tuple) -> floating-point number
#
#        Convert a time tuple in local time to seconds since the Epoch.
#        Note that mktime(gmtime(0)) will not generally return zero for most
#        time zones; instead the returned value will either be equal to that
#        of the timezone or altzone attributes on the time module.
#
# datalist[1]  = cpmtime
#
# parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext)
#
# cpmtime = dt.datetime.fromtimestamp(rectimestamp + cpms * saveinterval).strftime('%Y-%m-%d %H:%M:%S')
# datalist[1]  = cpmtime
                        
#
#def convert_cpmtime_to_struct_time( cpmtime ):
        #"%Y-%m-%d %H:%M:%S"
#

    
#
#def process_value_item_in_HistoryDataList( arg ):
#    return
#


#
#def process_values_in_HistoryDataList():
#    for i in g.HistoryDataList:
#        process_value_item_in_HistoryDataList( i )
#    #
#    return 0
#
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------

def test():
    return
#

#----------------------------------------------------------------------

def main():
#       test()
        if len(sys.argv) != 2:
                print( f"ERROR: Usage:  {sys.argv[0]} spir_file_path_and_name!" )
        #
        binFilePath = sys.argv[1]
        rc = makeGMC_History(binFilePath)
        return rc
#

#----------------------------------------------------------------------

if __name__ == "__main__":
    main()
#

#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------

