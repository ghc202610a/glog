#!/usr/bin/python3

import hashlib
import os


def get_file_hexdigest( file_name : str, digest_name : str ):
        with open( file_name, "rb" ) as f:
                hex_digest = hashlib.file_digest( f, digest_name ).hexdigest()
                #help(digest)
                #hex_digest = digest().hexdigest()
                return hex_digest
        #
#


def  sha_file_write( file_name : str, digest_name : str ):
        #
        sha_hexdigest = get_file_hexdigest( file_name, digest_name )
        #
        file_name_output = f"{file_name}.{digest_name}"
        #
        with open(  file_name_output, "w+" ) as f_output:
                print( f"{sha_hexdigest}  {file_name}", file=f_output )
        #
        #os.sync()
        #
        return [ file_name, sha_hexdigest, file_name_output ]
#


def main():
        filename = "/dev/null"
        hex_sha512 = get_file_hexdigest( filename, "sha512" )
        print( f"{hex_sha512}  {filename}" )

        hex_sha256 = get_file_hexdigest( filename, "sha256" )
        print( f"{hex_sha256}  {filename}" )

        hex_sha1 = get_file_hexdigest( filename, "sha1" )
        print( f"{hex_sha1}  {filename}" )
        #
        test_io_file = "/tmp/dummy123"
        #os.unlink( test_io_file )
        with open( test_io_file, "w+b") as f:
                pass
        #
        sfw = sha_file_write( test_io_file, "sha512" )
        #os.unlink( test_io_file )
        #os.unlink( sfw[2] )
        #os.sync()
        #
        return
#
#

if __name__ == "__main__":
        main()
#
