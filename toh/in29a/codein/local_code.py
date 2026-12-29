#----------------------------------------------------------------------

import time
import csv
import json
#import numpy


#----------------------------------------------------------------------

#----------------------------------------------------------------------

def localtime_get_epoch_time_from_strftime_string( string_Y_m_d_H_M_S : str ):
    """
    convert the output of strftime('%Y-%m-%d %H:%M:%S')

    A: to struct_time then to utc epoch time
    
     |  Data descriptors defined here:
     |
     |  tm_gmtoff
     |      offset from UTC in seconds
     |
     |  tm_hour
     |      hours, range [0, 23]
     |
     |  tm_isdst
     |      1 if summer time is in effect, 0 if not, and -1 if unknown
     |
     |  tm_mday
     |      day of month, range [1, 31]
     |
     |  tm_min
     |      minutes, range [0, 59]
     |
     |  tm_mon
     |      month of year, range [1, 12]
     |
     |  tm_sec
     |      seconds, range [0, 61])
     |
     |  tm_wday
     |      day of week, range [0, 6], Monday is 0
     |
     |  tm_yday
     |      day of year, range [1, 366]
     |
     |  tm_year
     |      year, for example, 1993
     |
     |  tm_zone
     |      abbreviation of timezone name
     |

    B: from struct_time to utc epoch time
    strptime(...) strptime(string, format) -> struct_time

        Parse a string to a time tuple according to a format specification.
        See the library reference manual for formatting codes (same as strftime()).

        %Y  Year with century as a decimal number.
        %m  Month as a decimal number [01,12].
        %d  Day of the month as a decimal number [01,31].
        %H  Hour (24-hour clock) as a decimal number [00,23].
        %M  Minute as a decimal number [00,59].
        %S  Second as a decimal number [00,61].


    B: then to the relative UNIX epoch time
    
        mktime(object, /)
        mktime(tuple) -> floating-point number

        Convert a time tuple in local time to seconds since the Epoch.
        Note that mktime(gmtime(0)) will not generally return zero for most
        time zones; instead the returned value will either be equal to that
        of the timezone or altzone attributes on the time module.

       strftime: %s     The number of seconds since the Epoch, 1970-01-01 00:00:00 +0000 (UTC).  (TZ) (Calculated from mktime(tm).)
       strptime: %s     The number of seconds since the Epoch, 1970-01-01 00:00:00 +0000 (UTC).  Leap seconds are not counted unless leap second support is available.

    >>> time.gmtime(0)
    time.struct_time(tm_year=1970, tm_mon=1, tm_mday=1, tm_hour=0, tm_min=0, tm_sec=0, tm_wday=3, tm_yday=1, tm_isdst=0)

    >>> time.localtime()
    time.struct_time(tm_year=2026, tm_mon=12, tm_mday=27, tm_hour=5, tm_min=53, tm_sec=48, tm_wday=6, tm_yday=361, tm_isdst=0)

    >>> time.mktime(time.gmtime(0))
    28800.0


    >>> time.mktime(time.gmtime(0))
    28800.0
    >>> time.localtime(0)
    time.struct_time(tm_year=1969, tm_mon=12, tm_mday=31, tm_hour=16, tm_min=0, tm_sec=0, tm_wday=2, tm_yday=365, tm_isdst=0)
    >>> time.mktime(time.localtime(0))
    0.0
    >>> time.mktime(time.gmtime(0))
    28800.0    # 
    """
    #
    # struct_time_result = strptime()...
    strptime_input_format_string = '%Y-%m-%d %H:%M:%S'
    strptime_result = time.strptime( string_Y_m_d_H_M_S, strptime_input_format_string )
    mktime_result_localtime_seconds_since_epoch = time.mktime( strptime_result )
    #
    return mktime_result_localtime_seconds_since_epoch
    #

#----------------------------------------------------------------------

#string_Y_m_d_H_M_S : str

def test_localtime_get_epoch_time_from_strftime_string():
    
    strftime_format = "%Y-%m-%d %H:%M:%S"
    
    arg = "1970-01-01 00:00:00"
    a = localtime_get_epoch_time_from_strftime_string( arg )
    print( f"{a, arg, strftime_format}" )
    
    t_localtime = time.localtime()
    
    localtime_strftime = time.strftime( strftime_format, t_localtime )
    
    #localtime_strftime_back_to_epoch_time
    arg = localtime_strftime
    a = localtime_get_epoch_time_from_strftime_string( arg )
    print( f"{a, arg, strftime_format}" )
    
    return
#

#----------------------------------------------------------------------

def handle_value_record( arg ):
    """
    """

    return;
#


#----------------------------------------------------------------------

def process_value_records( arg ):
    """
    """

    return;
#

#----------------------------------------------------------------------

def test():
    test_localtime_get_epoch_time_from_strftime_string()
    return
#
    
#----------------------------------------------------------------------

def main():
    test()
#

#----------------------------------------------------------------------

if __name__ == "__main__":
    main()
#

#----------------------------------------------------------------------

#----------------------------------------------------------------------

