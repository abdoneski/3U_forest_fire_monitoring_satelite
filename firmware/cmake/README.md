# CMake Cross-Compilation Toolchain (`firmware/cmake/`)

Defines the freestanding ARM bare-metal toolchain file [`arm-none-eabi.cmake`](arm-none-eabi.cmake) for compiling **`obc_flight.elf`** (Cortex-M4F hard-float) and **`eps_supervisor.elf`** (Cortex-M0+).

---

## Configuration Summary

- `CMAKE_SYSTEM_NAME Generic`, `CMAKE_SYSTEM_PROCESSOR arm`
- Compilers & binutils: `arm-none-eabi-gcc`, `arm-none-eabi-objcopy`, `arm-none-eabi-size`
- `CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY` (avoids host-linker failure during CMake probe on `-nostdlib` toolchains)
- Root-path search modes locked (`PROGRAM NEVER`, `LIBRARY ONLY`, `INCLUDE ONLY`)

## Usage

```bash
cmake -B firmware/build_arm -DCMAKE_TOOLCHAIN_FILE=cmake/arm-none-eabi.cmake firmware
cmake --build firmware/build_arm
```
