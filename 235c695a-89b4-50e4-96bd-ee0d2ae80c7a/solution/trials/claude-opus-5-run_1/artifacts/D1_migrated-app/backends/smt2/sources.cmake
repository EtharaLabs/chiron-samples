target_sources(yosys_objs PRIVATE backends/smt2/smt2.cc)

# yosys-smtbmc and yosys-witness are built from the top level CMakeLists.txt;
# these are the support modules they import at run time.
yosys_share_file(share/python3 backends/smt2/smtio.py)
yosys_share_file(share/python3 backends/smt2/ywio.py)
