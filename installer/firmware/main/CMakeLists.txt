# PINGO_BOARD=ttgo adds the T-Display screen; any other board is named after its chip
if(PINGO_BOARD STREQUAL "ttgo")
  set(LCD 1)
  set(BOARD_SRCS "ui.c")
else()
  set(LCD 0)
  set(PINGO_BOARD "${IDF_TARGET}")
endif()
idf_component_register(SRCS "main.c" "proto.c" "link.c" ${BOARD_SRCS} INCLUDE_DIRS "." REQUIRES pt en esp_driver_uart esp_driver_usb_serial_jtag esp_driver_gpio esp_timer esp_app_format esp_lcd esp_driver_spi)
target_compile_definitions(${COMPONENT_LIB} PRIVATE PINGO_TTGO=${LCD} PINGO_BOARD="${PINGO_BOARD}")
if(PINGO_EMULATOR)                       # Espressif's QEMU has no USB clock on the S3; only for tools/qemu_test.py. A value above 1 is an amount of RAM to hold back, to act as a chip that has less
  target_compile_definitions(${COMPONENT_LIB} PRIVATE PINGO_EMULATOR=${PINGO_EMULATOR})
endif()
