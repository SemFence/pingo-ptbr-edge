# the library comes straight from ../../c; --wrap only adds the clock around the reader and the decoder
set(C "${CMAKE_CURRENT_LIST_DIR}/../c")
if(PINGO_RAM)
  set(LF LDFRAGMENTS "ram.lf")
endif()
idf_component_register(SRCS "main.c" "${C}/pingo.c" "${C}/en_texto.c" "${C}/acoustic.c" "${C}/hn.c" INCLUDE_DIRS "${C}" "${PINGO_PESOS}" ${LF} REQUIRES esp_timer esp_driver_uart esp_rom vfs esp_partition)
target_compile_definitions(${COMPONENT_LIB} PRIVATE AC_MAXTOK=${PINGO_TOK} ${PINGO_DEFS})
target_compile_options(${COMPONENT_LIB} PRIVATE -O3 -Wno-misleading-indentation -ffast-math -fno-math-errno)
target_link_options(${COMPONENT_LIB} INTERFACE "-Wl,--wrap=ac_encode" "-Wl,--wrap=ac_dec_block")
