.PHONY: all dots examples
all: dots examples
dots:
examples:

.PHONY: test
test: stubnets.so
	../../../../build/$(PROGRAM_PREFIX)yosys -ql test1.log -m ./stubnets.so test.v -p "stubnets"
	../../../../build/$(PROGRAM_PREFIX)yosys -ql test2.log -m ./stubnets.so test.v -p "opt; stubnets"
	../../../../build/$(PROGRAM_PREFIX)yosys -ql test3.log -m ./stubnets.so test.v -p "techmap; opt; stubnets -report_bits"
	tail test1.log test2.log test3.log

stubnets.so: stubnets.cc
	../../../../build/$(PROGRAM_PREFIX)yosys-config --exec --cxx -I../../../../build/share/include --cxxflags --ldflags -o $@ -shared $^ --ldlibs

.PHONY: clean
clean:
	rm -f test1.log test2.log test3.log
	rm -f stubnets.so stubnets.d
