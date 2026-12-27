# the library comes straight from ../../c; --wrap only adds the clock around the reader and the decoder
set(C "${CMAKE_CURRENT_LIST_DIR}/../../c")
if(PINGO_RAM)
  set(LF LDFRAGMENTS "ram.lf")
endif()
idf_component_register(SRCS "main.c" "${C}/pingo.c" "${C}/pingo_texto.c" "${C}/acoustic.c" "${C}/hn.c" INCLUDE_DIRS "${C}" ${LF} REQUIRES esp_timer esp_driver_uart esp_rom vfs)
target_compile_definitions(${COMPONENT_LIB} PRIVATE AC_MAXTOK=96 ${PINGO_DEFS})
target_compile_options(${COMPONENT_LIB} PRIVATE -O3 -ffast-math -fno-math-errno)
target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=ac_encode" "-Wl,--wrap=ac_dec_frame")
