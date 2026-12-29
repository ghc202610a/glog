#----------------------------------------------------------------------
# Only used in example caller

binFilePath=""

#----------------------------------------------------------------------

#----------------------------------------------------------------------
hisConn=None

NAN = 999999999.9999

#----------------------------------------------------------------------
# Used in parser et. al.

HistoryDataList      = []
HistoryParseList     = []
HistoryCommentList   = []

#----------------------------------------------------------------------
#parseGMC_HIST()

# if not g.GMC_ClockIsDead:
GMC_ClockIsDead = False

GMC_DeviceDetected="GMC-800Re2.00"
GMC_locationBug="GMC-500+Re 1.18", "GMC-500+Re 1.21"
keepFF=True

# create the data for the database
# Index, DateTime, CPM, CPS, CPM1st, CPS1st, CPM2nd, CPS2nd,  Temp, Press, Humid, RMCPM
# datalist     = [None] * (g.datacolsDefault + 1) # (13 + 1) x None; DateTime plus 12 vars => 13, plus index => 14
datacolsDefault=13

#----------------------------------------------------------------------

#def parseCommentAdder(i, rectime, dbtype):
#
#    datalist     = [None] * 3   # 3 x None
#    datalist[0]  = i            # byte index
#    datalist[1]  = rectime      # DateTime
#    datalist[2]  = dbtype       # DateTime Stamp Info
##    #print("#{:5d}, {:19s}, {:}".format(i, rectime, dbtype))
#
#    g.HistoryCommentList.append(datalist)

#----------------------------------------------------------------------

#def parseValueAdder(i, cpx, CPSmode, rectimestamp, cpms, saveinterval, parsecomment, savetext):
#    """Add the parse results to the *.his list and commented *.his.parse list"""
#...
#    # create the data for the database
#    # Index, DateTime, CPM, CPS, CPM1st, CPS1st, CPM2nd, CPS2nd,  Temp, Press, Humid, RMCPM
#    datalist     = [None] * (g.datacolsDefault + 1) # (13 + 1) x None; DateTime plus 12 vars => 13, plus index => 14
#...
#    g.HistoryDataList.append (datalist)
#    g.HistoryParseList.append([i, parsecomment + savetext])
#...

#----------------------------------------------------------------------
#----------------------------------------------------------------------
#----------------------------------------------------------------------
