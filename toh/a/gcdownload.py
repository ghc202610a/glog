#!/usr/bin/env python3

import os
import sys
import select
import tty
#import pty
import termios
#import asyncio
import time
import json


def time_ms():
	return time.monotonic_ns() / 10**6
#

def open_devs( dev_in, dev_out ):
	fd_in = os.open( dev_in, flags=os.O_RDWR )
	fd_out = os.open( dev_out, flags=os.O_RDWR )
	return { dev_in: fd_in, dev_out: fd_out }
#


def terminal_flush( fd_in, fd_out ):
	deadline = time_ms() + 250
	while  time_ms() < deadline:
		if fd_in != None:
			result = termios.tcflush( fd_in, termios.TCIOFLUSH )
			result = termios.tcflow( fd_in, termios.TCION )
			result = termios.tcflow( fd_in, termios.TCOON )
		#
		if fd_out != None:
			result = termios.tcflush( fd_out, termios.TCIOFLUSH )
			result = termios.tcflow( fd_out, termios.TCION )
			result = termios.tcflow( fd_out, termios.TCOON )
		#
	#
	return 0
#


def get_terminal_attrs( fd ):
	atty = os.isatty( fd )
	if not atty:
		return None
	#
	# attrs[0] iflags
	# attrs[1] oflags
	# attrs[2] cflags (parity, baud, ...)
	# attrs[3] lflags
	# attrs[4] ispeed
	# attrs[5] ospeed
	# attrs[6] cc (control characters array)
	#
	fd_attrs  = termios.tcgetattr( fd )
	return fd_attrs
#


def set_terminal_attrs( fd, fd_attrs = None ):
	"""
	B0 = 0,     B1000000 = 4104,     B110 = 3,     
	!!!B115200 = 4098,     
	B1152000 = 4105,     B1200 = 9,     B134 = 4,     B150 = 5,     B1500000 = 4106,     B1800 = 10,     B19200 = 14,
	B200 = 6,     B2000000 = 4107,     B230400 = 4099,     B2400 = 11,     B2500000 = 4108,     B300 = 7,     B3000000 = 4109,     B3500000 = 4110,     B38400 = 15,
	B4000000 = 4111,     B460800 = 4100,     B4800 = 12,     B50 = 1,     B500000 = 4101,     B57600 = 4097,     B576000 = 4102,     B600 = 8,     B75 = 2,     B921600 = 4103,     B9600 = 13,     
	~BRKINT = 2,     
	BS0 = 0,     BS1 = 8192,     BSDLY = 8192,     
	CBAUD = 4111,     CBAUDEX = 4096,     CDSUSP = 25,     CEOF = 4,     CEOL = 0,     CEOT = 4,     CERASE = 127,     CFLUSH = 15,     CIBAUD = 269418496,     
	CINTR = 3,     CKILL = 21,     CLNEXT = 22,     CLOCAL = 2048,     CQUIT = 28,     CR0 = 0,     CR1 = 512,     CR2 = 1024,     CR3 = 1536,     CRDLY = 1536,     CREAD = 128,     CRPRNT = 18,     
	CRTSCTS = 2147483648,     CS5 = 0,     CS6 = 16,     CS7 = 32,     
	!!!CS8 = 48,     
	CSIZE = 48,     CSTART = 17,     CSTOP = 19,     CSTOPB = 64,     
	CSUSP = 26,     CWERASE = 23,     
	ECHO = 8,     ECHOCTL = 512,     ECHOE = 16,     ECHOK = 32,     ECHOKE = 2048,     ECHONL = 64,     ECHOPRT = 1024,     EXTA = 14,     EXTB = 15,     
	FF0 = 0,     FF1 = 32768,     FFDLY = 32768,     FIOASYNC = 21586,     FIOCLEX = 21585,     FIONBIO = 21537,     FIONCLEX = 21584,     FIONREAD = 21531,     FLUSHO = 4096,     
	HUPCL = 1024,     
	~ICANON = 2,     
	~ICRNL = 256,     
	IEXTEN = 32768,     
	~IGNBRK = 1,     
	~IGNCR = 128,     
	~IGNPAR = 4,     
	~IMAXBEL = 8192,     
	~INLCR = 64,     
	~INPCK = 16,     
	IOCSIZE_MASK = 1073676288,     IOCSIZE_SHIFT = 16,     
	~ISIG = 1,     
	~ISTRIP = 32,     
	~IUCLC = 512,     
	~IXANY = 2048,     
	~IXOFF = 4096,     
	~IXON = 1024,     
	NCC = 8,     NCCS = 32,     NL0 = 0,     NL1 = 256,     NLDLY = 256,     NOFLSH = 128,     N_MOUSE = 2,     N_PPP = 3,     N_SLIP = 1,     N_STRIP = 4,     N_TTY = 0,     
	OCRNL = 8,     OFDEL = 128,     OFILL = 64,     OLCUC = 2,     ONLCR = 4,     ONLRET = 32,     ONOCR = 16,     
	~OPOST = 1,     
	!!!PARENB = 256,     
	~PARMRK = 8,     
	PARODD = 512,     PENDIN = 16384,     
	TAB0 = 0,     TAB1 = 2048,     TAB2 = 4096,     TAB3 = 6144,     TABDLY = 6144,     TCFLSH = 21515,     TCGETA = 21509,     TCGETS = 21505,     TCIFLUSH = 0,     TCIOFF = 2,     TCIOFLUSH = 2,     
	TCION = 3,     TCOFLUSH = 1,     TCOOFF = 0,     TCOON = 1,     TCSADRAIN = 1,     TCSAFLUSH = 2,     TCSANOW = 0,     
	TCSBRK = 21513,     TCSBRKP = 21541,     
	TCSETA = 21510,     TCSETAF = 21512,     TCSETAW = 21511,     TCSETS = 21506,     TCSETSF = 21508,     TCSETSW = 21507,     TCXONC = 21514,     
	TIOCCONS = 21533,     TIOCEXCL = 21516,     TIOCGETD = 21540,     TIOCGICOUNT = 21597,     TIOCGLCKTRMIOS = 21590,     TIOCGPGRP = 21519,     TIOCGSERIAL = 21534,     
	TIOCGSOFTCAR = 21529,     TIOCGWINSZ = 21523,     TIOCINQ = 21531,     TIOCLINUX = 21532,     TIOCMBIC = 21527,     TIOCMBIS = 21526,     TIOCMGET = 21525,     
	TIOCMIWAIT = 21596,     TIOCMSET = 21528,     TIOCM_CAR = 64,     TIOCM_CD = 64,     TIOCM_CTS = 32,     TIOCM_DSR = 256,     TIOCM_DTR = 2,     TIOCM_LE = 1,     
	TIOCM_RI = 128,     TIOCM_RNG = 128,     TIOCM_RTS = 4,     TIOCM_SR = 16,     TIOCM_ST = 8,     TIOCNOTTY = 21538,     TIOCNXCL = 21517,     TIOCOUTQ = 21521,     
	TIOCPKT = 21536,     TIOCPKT_DATA = 0,     TIOCPKT_DOSTOP = 32,     TIOCPKT_FLUSHREAD = 1,     TIOCPKT_FLUSHWRITE = 2,     TIOCPKT_NOSTOP = 16,     TIOCPKT_START = 8,     TIOCPKT_STOP = 4,     
	TIOCSCTTY = 21518,     TIOCSERCONFIG = 21587,     TIOCSERGETLSR = 21593,     TIOCSERGETMULTI = 21594,     
	TIOCSERGSTRUCT = 21592,     TIOCSERGWILD = 21588,     TIOCSERSETMULTI = 21595,     TIOCSERSWILD = 21589,     TIOCSER_TEMT = 1,     TIOCSETD = 21539,     TIOCSLCKTRMIOS = 21591,     
	TIOCSPGRP = 21520,     TIOCSSERIAL = 21535,     TIOCSSOFTCAR = 21530,     TIOCSTI = 21522,     TIOCSWINSZ = 21524,     TOSTOP = 256,     
	VDISCARD = 13,     VEOF = 4,     VEOL = 11,     VEOL2 = 16,     VERASE = 2,     INTR = 0,     VKILL = 3,     VLNEXT = 15,     VMIN = 6,     VQUIT = 1,     VREPRINT = 12,     
	VSTART = 8,     VSTOP = 9,     VSUSP = 10,     VSWTC = 7,     VSWTCH = 7,     VT0 = 0,     VT1 = 16384,     VTDLY = 16384,     VTIME = 5,     VWERASE = 14,     
	~XCASE = 4,     
	XTABS = 6144, ,

	speed 115200 baud; rows 0; columns 0; line = 0;
	!intr = ^C; !quit = ^\; !erase = ^?; !kill = ^U; !eof = ^D; eol = <undef>;
	eol2 = <undef>; swtch = <undef>; start = ^Q; stop = ^S; susp = ^Z; rprnt = ^R;
	!werase = ^W; !lnext = ^V; !discard = ^O; min = 0; time = 0;
	-parenb -parodd -cmspar cs8 hupcl -cstopb !cread !!!NO clocal -crtscts
	-ignbrk -brkint -ignpar -parmrk -inpck -istrip -inlcr -igncr -icrnl -ixon -ixoff
	-iuclc -ixany -imaxbel -iutf8
	-opost -olcuc -ocrnl -onlcr -onocr -onlret -ofill -ofdel nl0 cr0 tab0 bs0 vt0 ff0
	-isig -icanon -iexten -echo -echoe -echok -echonl -noflsh -xcase -tostop -echoprt
	-echoctl -echoke -flusho -extproc

	
	
	"""
	#
	atty = os.isatty( fd )
	if not atty:
		return 0
	#
	# attrs[0] iflags
	# attrs[1] oflags
	# attrs[2] cflags (parity, baud, ...)
	# attrs[3] lflags
	# attrs[4] ispeed
	# attrs[5] ospeed
	# attrs[6] cc (control characters array)
	#
	termios.tcflush( fd, termios.TCOFLUSH )
	#
	# raw    same as -ignbrk -brkint -ignpar -parmrk -inpck -istrip -inlcr -igncr -icrnl -ixon -ixoff -icanon -opost -isig -iuclc -ixany -imaxbel -xcase min 1 time 0
	#
	#!!!
	speed = termios.B115200
	#speed = termios.B57600
	#speed = termios.B38400
	#speed = termios.B19200
	#speed = termios.B9600
	#speed = termios.B2400
	#
	fd_attrs_default = get_terminal_attrs( fd )
	#---------------------------------------------------------
	# set iflags for raw
	fd_attrs_default[0] = 0
	#---------------------------------------------------------
	# set oflags for raw
	fd_attrs_default[1] = 0
	#---------------------------------------------------------
	# set cflags for parity, stop bits, ...
	#fd_attrs_default[2] &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB)
	fd_attrs_default[2] &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB | termios.ISIG | termios.CLOCAL )
	#
	fd_attrs_default[2] |= (termios.CS8 | termios.CREAD)
	#fd_attrs_default[2] |= (termios.CRTSCTS | termios.TIOCM_CTS | termios.TIOCM_DTR)
	#fd_attrs_default[2] |= (termios.CS8 | termios.CLOCAL | termios.CREAD)
	#---------------------------------------------------------
	# set lflags for raw
	fd_attrs_default[3] = 0
	#---------------------------------------------------------	
	# set ispeed
	fd_attrs_default[4] = speed
	# set ospeed
	fd_attrs_default[5] = speed
	#---------------------------------------------------------
	# set cc control character array
	#!!!
	#fd_attrs_default[6][termios.VMIN] = 0
	#fd_attrs_default[6][termios.VMIN] = 1
	fd_attrs_default[6][termios.VMIN] = 2
	#fd_attrs_default[6][termios.VMIN] = 16
	fd_attrs_default[6][termios.VTIME] = 0
	#
	fd_attrs_selected = fd_attrs
	if fd_attrs_selected == None:
		fd_attrs_selected = fd_attrs_default
	#
	termios.tcsetattr( fd, termios.TCSAFLUSH, fd_attrs_selected )
	#
	result = tty.setraw( fd, termios.TCSANOW )
	#
	return 0
#


def siowrite( fd, bytes_data ):
	#
	data = bytes_data
	data_length = len(bytes_data)
	timeout_length = (200 + int(data_length))
	deadline = time_ms() + timeout_length
	written = 0
	#
	while written < data_length:
		if time_ms() >= deadline:
			break
		#
		timeout = 1
		_, ready, _ = select.select(  [], [fd], [], timeout  )
		if not ready:
			continue
		#
		try:
			write_size = len(data)
			# TEST ONLY!!!
			#write_size = 1
			data_to_write = data[0:write_size]
			rc = os.write( fd, data_to_write )
			if rc  > 0:
				written += rc
				data = bytes_data[written:]
				#print( f"written: {written}" )
				continue
			#
		except BlockingIOError:
			print("siowrite: BIO", file=sys.stderr )
			continue
		#
	#
	if written < data_length:
		print( f"ERROR: siowrite: write failed incomplete for written length: {written} vs. required: {data_length}, data: {str(bytes_data)}", file=sys.stderr )
	else:
		#print( f"siowrite OK", file=sys.stderr )
		pass
	#
	return written
#


def sioread( fd, bytes_requested, read_chunk_size ):
	#
	count_reads = 0
	count_selects = 0
	count_nodata = 0
	result = bytearray()
	timeout_length = 100 + (int(bytes_requested) / 4)
	deadline = time_ms() + timeout_length
	#
	bytes_remaining = bytes_requested
	#
	while len(result) <= bytes_requested:
		#
		if time_ms() >= deadline:
			break
		#
		count_selects += 1
		timeout = 0
		ready, _, _ = select.select( [fd], [], [], timeout )
		if not ready:
			continue
		#
		try:
			bytes_requested_now = read_chunk_size
			count_reads += 1
			data = os.read( fd, bytes_requested_now )
			data_len = len(data) if data != None else 0
		#
		except BlockingIOError:
			continue
		#
		if data_len <= 0:
			count_nodata += 1
			if not bytes_remaining:
				break
			#
		else:
			result.extend(data)
			bytes_remaining -= data_len
			data = bytes()
			#print( f"sioread: current len(result) {len(result)} vs. req. {bytes_requested}", file=sys.stderr )
		#
	#
	result_bytes = bytes(result)
	result_len = len(result_bytes)
	if result_len < bytes_requested:
		print( f"ERROR: sioread: incomplete result_len: {hex(result_len)} vs. requested: {hex(bytes_requested)}, partial result: {result.hex()}, (reads, selects, nodata) = {count_reads, count_selects, count_nodata}", file=sys.stderr )
	else:
		#print( f"sioread OK {hex(result_len)} vs. req. {hex(bytes_requested)}", file=sys.stderr )
		pass
	#
	result = bytes()
	return result_bytes
#


def do_perform_command_io( command_bytes, required_result_length, fd_in, fd_out, read_chunk_size=512, do_flush=False ):
	#
	if fd_in == None:
		print( f"ERROR: fd_in in None!", file=sys.stderr )
		exit(1)
	#
	if fd_out == None:
		print( f"ERROR: fd_out in None!", file=sys.stderr )
		exit(1)
	#
	if do_flush:
		terminal_flush( fd_in, fd_out )
		do_flush = False
	#
	written = 0
	command_length = len(command_bytes)
	#command_str_printable = bytearray( command_bytes ).decode(encoding='ascii', errors='replace' )
	command_str_printable = "<SPIR...>>"
	#try:
	written = siowrite( fd_out, command_bytes )
	if written != command_length:
		print( f"ERROR:  writing command: {command_str_printable}; written: {written} vs command_length: {command_length}", file=sys.stderr )
		return None
	#
	#except:
	#	print( f"ERROR:  writing command: {command_str}", file=sys.stderr )
	#	return None
	#
	if not required_result_length:
		return None
	#
	read_data = bytearray()
	read_data_len = 0
	bytes_read = 0
	empty_read_count_premature = 0
	empty_read_count_mature = 0
	required_data_count = required_result_length
	#
	while (empty_read_count_mature < 1) and (empty_read_count_premature < 8):
		read_result = None
		#try:
		delta = required_data_count - len(read_data)
		if delta > 0:
			required_data_count 	= delta
		else:
			required_data_count	= 0
		#
		read_chunk_size_to_use = read_chunk_size
		if read_chunk_size_to_use == None:
			max_read_chunk_size_to_use = 2048
			if required_data_count < max_read_chunk_size_to_use:
				read_chunk_size_to_use = max_read_chunk_size_to_use
			else:
				read_chunk_size_to_use = min( required_data_count, max_read_chunk_size_to_use )
			#
		#
		read_result = sioread( fd_in, required_data_count, read_chunk_size_to_use )
		if read_result != None:
			read_result_len = len( read_result )
		else:
			read_result_len = 0
		#
		#except:
		#	print( f"ERROR: reading response command: {command_str}; read_chunk_size_to_use: {read_chunk_size_to_use}; read_result_len: {read_result_len}", file=sys.stderr )
		#	return None
		if read_result_len:
			read_result_bytes = bytes( read_result )
			read_data.extend( read_result_bytes )
			read_data_len = len( read_data )
		else:
			#print( f"ERROR: sioread no data: {command_str_printable}; required_data_count: {hex(required_data_count)}, read_chunk_size_to_use: {hex(read_chunk_size_to_use)}", file=sys.stderr )
			if required_data_count > 0:
				empty_read_count_premature += 1
			#
			if required_data_count <= 0:
				empty_read_count_mature  += 1
			#
			continue
		#
	#
	# THIS FUNCTION MAY RETURN MORE THAN THE MINIMIM AMOUNT OF REQUESTED DATA
	#
	if read_data_len < required_result_length:
		print( f"ERROR: reading response for command: {bytearray(command_str, encoding='ascii', errors='replace').hex()}; required_result_length: {hex(required_result_length)}; read_result length: {hex(read_result_len)}", file=sys.stderr )
	#
	return (read_data, read_data_len)
#


def do_get_flash_data( fd_in, fd_out ):
	#
	print( "", file=sys.stderr )
	#
	#required_result_length = (2**22)
	required_result_length = (2**21) #GMC-800
	#!!!!!!
	#max_read_chunk_size_to_use = 128
	max_read_chunk_size_to_use = 2048
	#max_read_chunk_size_to_use = 4096
	#
	data_retrieved = bytearray()
	data_remaining = required_result_length
	offset_to_read = 0
	loop_count = 0
	#
	terminal_flush( fd_in, fd_out )
	#
	while data_remaining:
		# <SPIRa2a1a0l1l0>>
		# 12 bytes
		loop_count += 1
		read_chunk_size_to_use = min( max_read_chunk_size_to_use, data_remaining )
		required_command_result_length = read_chunk_size_to_use
		#
		command_prefix = bytes( "<SPIR", encoding="ascii" )
		command_suffix = bytes( ">>", encoding="ascii" )
		#
		command_ba = bytearray( command_prefix )
		#
		offset_to_read_msb  = ((offset_to_read >> 16) & 0xff)
		offset_to_read_nmsb = ((offset_to_read >> 8)  & 0xff)
		offset_to_read_lsb  = (offset_to_read & 0xff )
		offset_to_read_ba = bytearray( [offset_to_read_msb, offset_to_read_nmsb, offset_to_read_lsb] )
		command_ba.extend( offset_to_read_ba )
		#
		length_to_read = required_command_result_length
		length_to_read_msb = ( ( required_command_result_length >> 8) & 0xff )
		length_to_read_lsb = ( ( required_command_result_length ) & 0xff )
		length_to_read_ba = bytearray( [ length_to_read_msb, length_to_read_lsb ] )
		#
		spir_command_printable_ascii = command_prefix.decode() + "_" + offset_to_read_ba.hex() + "_" + length_to_read_ba.hex() + command_suffix.decode()
		#
		command_ba.extend( length_to_read_ba )
		command_ba.extend( command_suffix )
		#
		spir_command_length_bytes = 12
		if len(command_ba) != spir_command_length_bytes:
			print( f"do_get_flash_data: spir_command_length_bytes invalid: {spir_command_length_bytes} !", file=sys.stderr )
			exit(1)
		#
		print( f"do_get_flash_data: {spir_command_printable_ascii}", file=sys.stderr )
		#
		read_result, read_result_len = do_perform_command_io( command_ba, required_command_result_length, fd_in, fd_out, read_chunk_size=read_chunk_size_to_use, do_flush=False )
		if read_result == None:
			print( f"ERROR: do_get_flash_data: do_perform_command_io failed with None result offset_to_read: {offset_to_read_ba.hex()}, length_to_read: {length_to_read_ba.hex()} !", file=sys.stderr )
			return None
		#
		if read_result_len < required_command_result_length:
			print( f"ERROR: do_get_flash_data: read_result_len: {read_result_len} <= required_comand_result_length: {required_command_result_length}", file=sys.stderr )
			#return None
		else:
			print( f"OK: do_get_flash_data: read_result_len = {hex(read_result_len)}", file=sys.stderr )
		#
		read_result_bytes = bytes( read_result )
		data_retrieved.extend( read_result_bytes )
		data_remaining = ( required_result_length - len(data_retrieved) )
		offset_to_read += read_result_len
	#
	if (data_remaining != 0) or ( len(data_retrieved) != required_result_length ):
		print( f"ERROR: do_get_flash_data: Failed reading data: read: {len(data_retrieved)}, remaining: {data_remaining}", file=sys.stderr )
		return None
	#
	print( f"do_get_flash_data: returning len: {hex(len(data_retrieved))}", file=sys.stderr )
	print( "", file=sys.stderr )
	print( "", file=sys.stderr )
	print( "", file=sys.stderr )
	print( "*** SUCCESS: do_get_data_flash", file=sys.stderr )
	#
	terminal_flush( fd_in, fd_out )
	#
	return data_retrieved
#


def flash_data_str( data ):
	output = bytearray(data).hex()
	return output
#


def do_getver( fd_in, fd_out ):
	#
	maximum_result_length = 14
	minimum_result_length = 13
	#
	command = bytes( "<GETVER>>", encoding="ascii" )
	#
	read_result, read_result_len = do_perform_command_io( command, minimum_result_length, fd_in, fd_out, do_flush=True )
	#
	if read_result_len:
		read_result_bytes = bytes( read_result )
	#
	if read_result_len >= minimum_result_length and read_result_len <= maximum_result_length:
		print( f"*** SUCCESS: do_getver bytes: {read_result_len}", file=sys.stderr )
	else:
		return None
	#
	return read_result_bytes
#


def getver_str( data ):
	#output = bytearray(data).hex()
	output = data.decode(encoding='ascii', errors='ignore')
	return output
#


def do_getserial( fd_in, fd_out ):
	#
	maximum_result_length = 7
	minimum_result_length = 7
	#
	command = bytes( "<GETSERIAL>>", encoding="ascii" )
	#
	read_result, read_result_len = do_perform_command_io( command, minimum_result_length, fd_in, fd_out, do_flush=True )
	#
	if read_result == None:
		return None
	#
	if read_result_len >= minimum_result_length and read_result_len <= maximum_result_length:
		print( f"*** SUCCESS: do_getserial bytes: {read_result_len}", file=sys.stderr )
	else:
		print( f"*** ERROR: do_getserial bytes: {read_result_len}", file=sys.stderr )
		return None
	#
	read_result_bytes = bytes( read_result )
	return read_result_bytes
#


def getserial_str( data ):
	output = bytearray(data).hex(":")
	return output
#


def do_getvolt( fd_in, fd_out ):
	#
	maximum_result_length = 1
	minimum_result_length = 5
	#
	#
	command = bytes( "<GETVOLT>>", encoding="ascii" )
	#
	read_result, read_result_len = do_perform_command_io( command, minimum_result_length, fd_in, fd_out, do_flush=True )
	#
	if read_result_len >= minimum_result_length and read_result_len <= maximum_result_length:
		print( f"*** SUCCESS: do_getvolt bytes: {read_result_len}", file=sys.stderr )
	else:
		print( f"*** ERROR: do_getvolt bytes: {read_result_len}", file=sys.stderr )
		return None
	#
	read_result_bytes = bytes( read_result )
	return read_result_bytes
#


def getvolt_str( data ):
	tmp = (float(int(data[0])) / 10.0)
	output = str( tmp )
	return output
#


def do_getcpm( fd_in, fd_out ):
	#
	maximum_result_length = 7
	minimum_result_length = 7
	#
	command = bytes( "<GETCPM>>", encoding="ascii" )
	#
	read_result, read_result_len = do_perform_command_io( command, minimum_result_length, fd_in, fd_out, do_flush=True )
	#
	if read_result_len >= minimum_result_length and read_result_len <= maximum_result_length:
		print( f"*** SUCCESS: do_getcpm bytes: {read_result_len}", file=sys.stderr )
	else:
		print( f"*** ERROR: do_getcpm bytes: {read_result_len}", file=sys.stderr )
		return None
	#
	read_result_bytes = bytes( read_result )
	return read_result_bytes
#


def getcpm_str( data ):
	tmp = bytearray( data )
	msb = int(tmp[0])
	lsb = int(tmp[1])
	value = ((msb << 8) + lsb)
	output = str( f"{value:04d}" )
	return output
#


def do_getcfg( fd_in, fd_out ):
	#
	required_result_length = 512 # GMC-800
	minimum_result_length = required_result_length
	maximum_result_length = required_result_length
	#
	command = bytes( "<GETCFG>>", encoding="ascii" )
	#
	max_read_chunk_size_to_use = 512
	read_chunk_size_to_use = min( max_read_chunk_size_to_use, required_result_length )
	#
	read_result, read_result_len = do_perform_command_io( command, required_result_length, fd_in, fd_out, read_chunk_size=read_chunk_size_to_use, do_flush=True )
	#
	if read_result_len >= minimum_result_length and read_result_len <= maximum_result_length:
		print( f"*** SUCCESS: do_getcfg bytes: {read_result_len}", file=sys.stderr )
	else:
		print( f"*** ERROR: do_getcfg bytes: {read_result_len}", file=sys.stderr )
		return None
	#
	read_result_bytes = bytes( read_result )
	return read_result_bytes
#


def getcfg_str( data ):
	output = bytearray(data).hex()
	return output
#




def perform_io( fd_in, fd_out ):
	#
	time_time	= time.time()
	time_localtime	= time.localtime( time_time )
	time_file_name_string = f"{int(time_time):010d}_{time_localtime.tm_year}_{time_localtime.tm_mon:02d}_{time_localtime.tm_mday:02d}_{time_localtime.tm_hour:02d}{time_localtime.tm_min:02d}{time_localtime.tm_sec:02d}"
	#
	print( f"{int(time_time):010d} {time_file_name_string} {time_localtime}", file=sys.stderr )
	#
	enable_getver 		= True
	enable_getserial	= True
	enable_getvolt		= False
	enable_getcpm		= False
	enable_getcfg		= True
	enable_spir		= True
	#
	device_serial_required_result_length = 7
	device_serial_str = str()
	device_serial = None
	if enable_getserial:
		device_serial = do_getserial( fd_in, fd_out )
		if device_serial == None or len(device_serial) != device_serial_required_result_length:
			print( f"ERROR: do_getserial failed!", file=sys.stderr )
			device_serial = None
		else:
			device_serial_str = getserial_str( device_serial )
		#
	#
	device_cpm_required_result_length = 2
	device_cpm_str = str()
	device_cpm = None
	if enable_getcpm:
		device_cpm = do_getcpm( fd_in, fd_out )
		if device_cpm == None or len(device_cpm) != device_cpm_required_result_length:
			print( f"ERROR: do_getcpm failed!", file=sys.stderr )
			device_cpm = None
			enable_getcpm = False
		else:
			device_cpm_str = getcpm_str( device_cpm )
		#
	#
	device_version_required_result_length = 13
	device_version_str = str()
	device_version  = None
	if enable_getver:
		device_version = do_getver( fd_in, fd_out )
		if device_version == None:
			print( f"ERROR: do_getver failed!", file=sys.stderr )
		else:
			if len(device_version) != device_version_required_result_length:
				print( f"ERROR: do_getver failed, len, device_version: {len(device_version)} {device_version} !", file=sys.stderr )
				device_version = None
			else:
				device_version_str = getver_str( device_version )
			#
		#
	#
	device_volt_required_result_length = 1
	device_volt_str = str()
	device_volt = None
	if enable_getvolt:
		device_volt = do_getvolt( fd_in, fd_out )
		if device_volt == None or len(device_volt) != device_volt_required_result_length:
			print( f"ERROR: do_getvolt failed!", file=sys.stderr )
			device_volt = None
			enable_getvolt = False
		else:
			device_volt_str = getvolt_str( device_volt )
		#
	#
	device_cfg_required_result_length = 512 # GMC-800
	device_cfg_str = str()
	device_cfg = None
	if enable_getcfg:
		device_cfg = do_getcfg( fd_in, fd_out )
		if device_cfg == None or len(device_cfg) != device_cfg_required_result_length:
			print( f"ERROR: do_getcfg failed!", file=sys.stderr )
			device_cfg = None
			enable_getcfg = False
		else:
			device_cfg_str = getcfg_str( device_cfg )
		#
	#
	device_flash_data_required_result_length = (2**21) # GMC-800
	device_flash_data_str = str()
	device_flash_data = None
	if enable_spir:
		device_flash_data = do_get_flash_data( fd_in, fd_out )
		if device_flash_data == None :
			print( f"ERROR: do_get_device_flash_data failed: None!", file=sys.stderr )
			device_flash_data = None
		else:
			if len(device_flash_data) != device_flash_data_required_result_length:
				print( f"ERROR: do_get_device_flash_data failed: length: {hex(len(device_flash_data))}, length required: {hex(device_flash_data_required_result_len)} !", file=sys.stderr )
				device_flash_data = None
				enable_spir = False
			else:
				device_flash_data_str = flash_data_str( device_flash_data )
			#
		#
	#
	result = {
			"GETVER": 	[ device_version,	device_version_str ],
			"GETSER":	[ device_serial,	device_serial_str ],
			"GETVOLT": 	[ device_volt,		device_volt_str ],
			"GETCPM": 	[ device_cpm,		device_cpm_str ],
			"GETCFG":	[ device_cfg,		device_cfg_str ],
			"SPIR":		[ device_flash_data,	device_flash_data_str ],
	}
	#
	result_strings = {
		"GETVER":	[ device_version_str ],
		"GETSER":	[ device_serial_str ],
		"GETVOLT": 	[ device_volt_str ],
		"GETCPM": 	[ device_cpm_str ],
		"GETCFG":	[ device_cfg_str ],
		"SPIR":		[ device_flash_data_str ],
	}
	#
	filename_log		= f"gc_{time_file_name_string}_log_json.txt"
	filename_spir_blob	= f"gc_{time_file_name_string}_spir_blob.dat"
	filename_spir_hex	= f"gc_{time_file_name_string}_spir_hex.txt"
	filename_getcfg_blob	= f"gc_{time_file_name_string}_getcfg_blob.dat"
	filename_getcfg_hex	= f"gc_{time_file_name_string}_getcfg_hex.dat"
	#
	with open( filename_log, "x+b" ) as f:
		result_strings2 = {
			"GETVER":	[ device_version_str ],
			"GETSER":	[ device_serial_str ],
			"GETVOLT": 	[ device_volt_str ],
			"GETCPM": 	[ device_cpm_str ],
		}
		#
		js = json.dumps( result_strings2 )
		print( js, sys.stderr )
		data = bytes(js, encoding="ascii")
		data_len = len(data)
		written = f.write( data )
		if written != data_len:
			print( f"ERROR: writing filename_log: write mismatch: written: {written} vs. total: {data_len} ", sys.stderr )
		#
	#
	if enable_spir and device_flash_data != None:
		#
		with open( filename_spir_blob, "x+b" ) as f:
			data = bytes(device_flash_data)
			data_len = len(data)
			written = f.write( data )
			if written != data_len:
				print( f"ERROR: writing filename_spir_blob: write mismatch: written: {written} vs. total: {data_len} ", sys.stderr )
				return -1
			#
		#
		with open( filename_spir_hex, "x+b" ) as f:
			data = bytes( result_strings["SPIR"][0], encoding='ascii' )
			data_len = len(data)
			written = f.write( data )
			if written != data_len:
				print( f"ERROR: writing filename_spir_hex: write mismatch: written: {written} vs. total: {data_len} ", sys.stderr )
				return -1
			#
		#
	#
	if enable_getcfg and device_cfg != None:
		with open( filename_getcfg_blob, "x+b" ) as f:
			data = bytes(device_cfg)
			data_len = len(data)
			written = f.write( data )
			if written != data_len:
				print( f"ERROR: writing filename_getcfg_blob: write mismatch: written: {written} vs. total: {data_len} ", sys.stderr )
				return -1
			#
		#
		with open( filename_getcfg_hex, "x+b" ) as f:
			data = bytes( result_strings["GETCFG"][0], encoding='ascii' )
			data_len = len(data)
			written = f.write( data )
			if written != data_len:
				print( f"ERROR: writing filename_getcfg_hex: write mismatch: written: {written} vs. total: {data_len} ", sys.stderr )
				return -1
			#
		#
	#
	return result
#


def handle_results( results ):
	for key in results:
		if results[key][0] == None:
			continue
		#
		if key == "SPIR":
			datalen = len(results[key][0])
			print( f"SPIR length: {hex(datalen)}", file=sys.stderr )
			continue
		if key == "GETCFG":
			datalen = len(results[key][0])
			print( f"GETCFG length: {hex(datalen)}", file=sys.stderr )
			continue
		#
		print( f"{key}, {results[key][0]}, {results[key][1]}", file=sys.stderr )
		#
	#
	return
#


def main():
	dev_in = sys.argv[1]
	dev_out = sys.argv[2]
	#
	dev_fds = open_devs( dev_in, dev_out )
	#
	if dev_fds[dev_in] == None:
		print( f"Cannot open input device: {dev_in}", file=sys.stderr )
		exit(1)
	#
	fd_in = dev_fds[dev_in]
	#
	if dev_fds[dev_out] == None:
		print( f"Cannot open output device: {dev_out}", file=sys.stderr )
		exit(1)
	#
	fd_out = dev_fds[dev_out]
	#
	terminal_attrs_to_restore_fd_in  = get_terminal_attrs( fd_in )
	terminal_attrs_to_restore_fd_out = get_terminal_attrs( fd_out )
	#
	set_terminal_attrs( fd_in )
	set_terminal_attrs( fd_out )
	#
	results = perform_io( fd_in, fd_out )
	handle_results( results )
	#
	print( "Done.", file=sys.stderr )
	deadline = time_ms() + 20000
	while time_ms() < deadline:
		pass
	#
	set_terminal_attrs( fd_in, fd_attrs = terminal_attrs_to_restore_fd_in )
	set_terminal_attrs( fd_out, fd_attrs = terminal_attrs_to_restore_fd_out )
	#
	return 0
#


if __name__ == "__main__":
	main()

#

