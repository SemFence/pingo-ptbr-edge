# One language: the published engine, text front end and weights of ../../../${DIR}, compiled with its own names so that
# both languages fit in the same firmware. The only change to the engine, made on a copy in the build folder: the table
# with the vocoder's weights in RAM (79 KB) is shared, and voice_forget() makes the engine fill it again.
get_filename_component(SRC "${CMAKE_CURRENT_LIST_DIR}/../../../${DIR}" ABSOLUTE)
set(GEN "${CMAKE_CURRENT_BINARY_DIR}/gen")
if(PINGO_BOARD STREQUAL "ttgo" OR IDF_TARGET MATCHES "^(esp32|esp32s3|esp32c5|esp32c6|esp32p4)$")
  set(IN_RAM 1)        # faster; the other chips do not have the RAM and read the weights from flash
else()
  set(IN_RAM 0)
endif()
if(NOT CMAKE_BUILD_EARLY_EXPANSION)
  file(READ "${SRC}/esp32/c/hn.c" HN)
  set(OWN "static wt W16[NW16 + 4] __attribute__((aligned(4)));")
  string(FIND "${HN}" "${OWN}" AT)
  if(AT EQUAL -1)
    message(FATAL_ERROR "hn.c changed: look at voices/voice.cmake")
  endif()
  string(REPLACE "${OWN}" "extern wt pingo_w16[];\n#define W16 pingo_w16\n_Static_assert(NW16 + 4 <= PINGO_W16, \"PINGO_W16\");" HN "${HN}")
  string(APPEND HN "\nvoid hn_forget(void) { ready = 0; }\n")
  file(CONFIGURE OUTPUT "${GEN}/${LANG}_hn.c" CONTENT "${HN}" @ONLY)
  foreach(F pingo acoustic)
    file(READ "${SRC}/esp32/c/${F}.c" TEXT)
    file(CONFIGURE OUTPUT "${GEN}/${LANG}_${F}.c" CONTENT "${TEXT}" @ONLY)
  endforeach()
endif()
if(IDF_TARGET STREQUAL "esp32")
  set(LF LDFRAGMENTS "${COMPONENT_DIR}/ram.lf")
endif()
idf_component_register(
  SRCS "voice.c" "${GEN}/${LANG}_pingo.c" "${GEN}/${LANG}_acoustic.c" "${GEN}/${LANG}_hn.c" "${SRC}/common/${LANG}_text.c"
  INCLUDE_DIRS "${COMPONENT_DIR}/.."
  PRIV_INCLUDE_DIRS "${SRC}/esp32/c" "${SRC}/common" "${SRC}/weights/esp32" "${SRC}/weights"
  ${LF})
set(NAMES "")
foreach(N pingo_start pingo_next pingo_say pingo_say_ids pingo_size ac_encode ac_durations ac_dec_init ac_dec_block hn_init hn_next hn_forget)
  list(APPEND NAMES "${N}=${LANG}_${N}")
endforeach()
if(NOT CONFIG_FREERTOS_UNICORE)
  list(APPEND NAMES PINGO_TWO_CORES=1)
endif()
target_compile_definitions(${COMPONENT_LIB} PRIVATE ${NAMES} AC_MAXTOK=96 HN_W8=1 PINGO_W16=81000 PINGO_WEIGHTS_IN_RAM=${IN_RAM} VOICE=voice_${LANG})
target_compile_definitions(${COMPONENT_LIB} INTERFACE PINGO_W16=81000 PINGO_WEIGHTS_IN_RAM=${IN_RAM})
target_compile_options(${COMPONENT_LIB} PRIVATE -O3 -ffast-math -fno-math-errno)
