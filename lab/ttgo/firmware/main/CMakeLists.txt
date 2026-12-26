# weights and headers come straight from release/edge/c (the published model); acoustic_fast.c and vocoder_fast.c are its runtime with ESP32 kernels
# PINGO_BOARD=ttgo adds the T-Display screen; any other board is named after its chip
if(PINGO_BOARD STREQUAL "ttgo")
  set(LCD 1)
  set(BOARD_SRCS "ui.c")
else()
  set(LCD 0)
  set(PINGO_BOARD "${IDF_TARGET}")
endif()
set(EDGE "${CMAKE_CURRENT_LIST_DIR}/../../../release/edge/c")
idf_component_register(SRCS "main.c" "proto.c" "link.c" ${BOARD_SRCS} "kernels.c" "acoustic_fast.c" "vocoder_fast.c" "vocoder_fx.c" INCLUDE_DIRS "." "${EDGE}" REQUIRES esp_driver_uart esp_driver_usb_serial_jtag esp_driver_gpio esp_timer esp_app_format esp_lcd esp_driver_spi)
target_compile_definitions(${COMPONENT_LIB} PRIVATE XS_FAST_MATH AC_MAXTOK=128 PINGO_TTGO=${LCD} PINGO_BOARD="${PINGO_BOARD}")
target_compile_options(${COMPONENT_LIB} PRIVATE -O3 -ffast-math -fno-math-errno)
if(PINGO_EMULATOR)                       # Espressif's QEMU has no USB clock on the S3; only for tools/qemu_test.py. A value above 1 is an amount of RAM to hold back, to act as a chip that has less
  target_compile_definitions(${COMPONENT_LIB} PRIVATE PINGO_EMULATOR=${PINGO_EMULATOR})
endif()
