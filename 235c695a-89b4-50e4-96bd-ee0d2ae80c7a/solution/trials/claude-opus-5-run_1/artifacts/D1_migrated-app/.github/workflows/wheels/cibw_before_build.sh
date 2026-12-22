set -e
set -x

# The CMake build driver and the build tool it generates for
python3 -m pip install cmake ninja

# DEBUG: show python3 and python3-config outputs
if [ "$(uname)" != "Linux" ]; then
    # https://github.com/pypa/cibuildwheel/issues/2021
    ln -s $(dirname $(readlink -f $(which python3)))/python3-config $(dirname $(which python3))/python3-config
fi
python3 --version
python3-config --includes
