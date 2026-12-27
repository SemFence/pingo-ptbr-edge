# The engine comes straight from ../c, the text front end from ../../common and the weights from ../../weights.
# --wrap only adds a clock around the reader and the decoder.
set(C "${CMAKE_CURRENT_LIST_DIR}/../c")
set(ROOT "${CMAKE_CURRENT_LIST_DIR}/../..")
if(PINGO_CODE_IN_RAM)
  set(LF LDFRAGMENTS "ram.lf")
endif()
idf_component_register(
  SRCS "main.c" "${C}/pingo.c" "${C}/acoustic.c" "${C}/hn.c" "${ROOT}/common/en_text.c"
  INCLUDE_DIRS "${C}" "${ROOT}/common" "${ROOT}/weights/esp32" "${ROOT}/weights"
  ${LF}
  REQUIRES esp_timer esp_driver_uart esp_rom vfs esp_partition)
target_compile_definitions(${COMPONENT_LIB} PRIVATE
  AC_MAXTOK=${CONFIG_PINGO_SOUNDS_AT_A_TIME}
  PINGO_WEIGHTS_IN_RAM=$<BOOL:${CONFIG_PINGO_WEIGHTS_IN_RAM}>
  ${PINGO_DEFS})
target_compile_options(${COMPONENT_LIB} PRIVATE -O3 -ffast-math -fno-math-errno)
target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=ac_encode" "-Wl,--wrap=ac_dec_block")
