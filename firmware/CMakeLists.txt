cmake_minimum_required(VERSION 3.16)
project(cubesat_fsw C)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_STANDARD_REQUIRED ON)
set(CMAKE_C_EXTENSIONS OFF)

set(COMMON_FLAGS -Wall -Wextra -Werror -Wno-unused-function)

set(CORE_SRCS
    core/crc32.c
    core/sched.c
    core/csp_lite.c
    core/fram_store.c
    core/mode_fdir.c
)

set(APP_SRCS
    apps/adcs_ctrl.c
    apps/comms_mgr.c
    apps/wildfire_mgr.c
)

if(CMAKE_CROSSCOMPILING)
    # Freestanding zero-malloc ARM Cortex-M4F OBC firmware (includes full mission apps)
    add_executable(obc_flight.elf
        ${CORE_SRCS}
        ${APP_SRCS}
        hal/hal_stm32.c
        src/startup_stm32l496.c
        src/main_obc.c
    )
    target_include_directories(obc_flight.elf PRIVATE include core apps)
    target_compile_options(obc_flight.elf PRIVATE
        ${COMMON_FLAGS} -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
        -Os -ffreestanding -fno-builtin -ffunction-sections -fdata-sections
    )
    target_link_options(obc_flight.elf PRIVATE
        -mcpu=cortex-m4 -mthumb -mfpu=fpv4-sp-d16 -mfloat-abi=hard
        -nostdlib -ffreestanding -Wl,--gc-sections
        -T${CMAKE_CURRENT_SOURCE_DIR}/linker/stm32l496rg.ld
    )

    # Freestanding zero-malloc ARM Cortex-M0+ EPS supervisor firmware
    add_executable(eps_supervisor.elf
        core/crc32.c
        core/csp_lite.c
        core/fram_store.c
        eps_fw/eps_logic.c
        hal/hal_stm32.c
        eps_fw/startup_stm32g0b1.c
        eps_fw/eps_supervisor.c
    )
    target_include_directories(eps_supervisor.elf PRIVATE include core eps_fw)
    target_compile_options(eps_supervisor.elf PRIVATE
        ${COMMON_FLAGS} -mcpu=cortex-m0plus -mthumb
        -Os -ffreestanding -fno-builtin -ffunction-sections -fdata-sections
    )
    target_link_options(eps_supervisor.elf PRIVATE
        -mcpu=cortex-m0plus -mthumb
        -nostdlib -ffreestanding -Wl,--gc-sections
        -T${CMAKE_CURRENT_SOURCE_DIR}/eps_fw/stm32g0b1cb.ld
    )
else()
    enable_testing()
    add_library(cubesat_core STATIC ${CORE_SRCS} eps_fw/eps_logic.c hal/hal_mock.c)
    target_include_directories(cubesat_core PUBLIC include core apps eps_fw)
    target_compile_options(cubesat_core PUBLIC ${COMMON_FLAGS} -O2 -g)

    foreach(t test_fram_crc test_csp_packets test_i2c_recovery test_fdir_modes test_eps_supervisor)
        add_executable(${t} tests/${t}.c)
        target_link_libraries(${t} PRIVATE cubesat_core)
        target_compile_options(${t} PRIVATE ${COMMON_FLAGS})
        add_test(NAME ${t} COMMAND ${t})
    endforeach()

    if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/sim/orbital_sil.c")
        add_executable(test_orbital_sil
            sim/orbital_sil.c
            ${APP_SRCS}
        )
        target_link_libraries(test_orbital_sil PRIVATE cubesat_core m)
        target_compile_options(test_orbital_sil PRIVATE ${COMMON_FLAGS})
        add_test(NAME test_orbital_sil COMMAND test_orbital_sil)
    endif()
endif()
