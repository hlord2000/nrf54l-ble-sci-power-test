#!/usr/bin/env bash
# Helper to activate an nRF Connect SDK toolchain environment before running west.
# Override NCS_TOOLCHAIN_DIR and ZEPHYR_BASE to match your local NCS installation.

TC="${NCS_TOOLCHAIN_DIR:-$HOME/ncs/toolchains/default}"
export PATH="$TC/bin:$TC/usr/bin:$TC/usr/local/bin:$TC/opt/bin:$TC/opt/nanopb/generator-bin:$TC/nrfutil/bin:$TC/opt/zephyr-sdk/gnu/arm-zephyr-eabi/bin:$TC/opt/zephyr-sdk/gnu/riscv64-zephyr-elf/bin:$PATH"
export LD_LIBRARY_PATH="$TC/lib:$TC/lib/x86_64-linux-gnu:$TC/usr/local/lib:${LD_LIBRARY_PATH:-}"
export GIT_EXEC_PATH="$TC/usr/local/libexec/git-core"
export GIT_TEMPLATE_DIR="$TC/usr/local/share/git-core/templates"
export PYTHONHOME="$TC/usr/local"
export PYTHONPATH="$TC/usr/local/lib/python3.12:$TC/usr/local/lib/python3.12/site-packages"
export ZEPHYR_TOOLCHAIN_VARIANT="zephyr/gnu"
export ZEPHYR_SDK_INSTALL_DIR="$TC/opt/zephyr-sdk"
export ZEPHYR_BASE="${ZEPHYR_BASE:-$HOME/ncs/zephyr}"

if [ $# -gt 0 ]; then
    exec "$@"
fi
