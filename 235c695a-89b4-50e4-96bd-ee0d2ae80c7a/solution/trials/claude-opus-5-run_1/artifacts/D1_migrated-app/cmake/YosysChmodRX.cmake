# `chmod -R a+rX <dir>`: make everything readable, and keep directories (and
# anything already executable) traversable.
#
# Run as:  cmake -DDIRECTORY=<dir> -P YosysChmodRX.cmake

file(GLOB_RECURSE _files LIST_DIRECTORIES TRUE "${DIRECTORY}/*")
list(APPEND _files "${DIRECTORY}")

foreach(_path IN LISTS _files)
	if(IS_DIRECTORY "${_path}")
		file(CHMOD "${_path}" PERMISSIONS
			OWNER_READ OWNER_WRITE OWNER_EXECUTE
			GROUP_READ GROUP_EXECUTE
			WORLD_READ WORLD_EXECUTE)
	else()
		file(CHMOD "${_path}" PERMISSIONS
			OWNER_READ OWNER_WRITE
			GROUP_READ
			WORLD_READ)
	endif()
endforeach()
