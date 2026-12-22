# Turn one of the Python drivers in backends/smt2 into an executable program by
# filling in where it should look for the share/python3 modules.
#
# Run as:  cmake -DINPUT=.. -DOUTPUT=.. -DPROGRAM_PREFIX=.. -P YosysSysPath.cmake

file(READ "${INPUT}" _contents)

set(_sys_path
	"sys.path += [os.path.dirname(os.path.realpath(__file__)) + p for p in [\"/share/python3\", \"/../share/${PROGRAM_PREFIX}yosys/python3\"]]")

string(REPLACE "##yosys-sys-path##" "${_sys_path}" _contents "${_contents}")

file(WRITE "${OUTPUT}.new" "${_contents}")
file(CHMOD "${OUTPUT}.new"
	PERMISSIONS
		OWNER_READ OWNER_WRITE OWNER_EXECUTE
		GROUP_READ GROUP_EXECUTE
		WORLD_READ WORLD_EXECUTE)
file(RENAME "${OUTPUT}.new" "${OUTPUT}")
