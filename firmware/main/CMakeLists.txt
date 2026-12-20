set(DOVE_MODEL_PATH "wake.tflite" CACHE FILEPATH "Wake-word model to embed as wake.tflite")
option(DOVE_ENABLE_PUMP "Enable the connected pump output" OFF)
option(DOVE_COLLECTION "Stream microphone audio over USB for dataset collection" OFF)

set(dove_sources main.c pump.c wake.cpp)
if(DOVE_COLLECTION)
    if(DOVE_ENABLE_PUMP)
        message(FATAL_ERROR "The collection firmware requires DOVE_ENABLE_PUMP=OFF")
    endif()
    list(APPEND dove_sources collection.c)
endif()

idf_component_register(SRCS ${dove_sources} EMBED_FILES "${DOVE_MODEL_PATH}"
    INCLUDE_DIRS "." PRIV_REQUIRES esp_driver_i2s esp_driver_gpio esp_timer esp_psram esp_driver_usb_serial_jtag esp_rom)

if(DOVE_ENABLE_PUMP)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE PUMP_ENABLED=1)
endif()
if(DOVE_COLLECTION)
    get_filename_component(dove_model_file "${DOVE_MODEL_PATH}" ABSOLUTE BASE_DIR "${CMAKE_CURRENT_LIST_DIR}")
    file(SHA256 "${dove_model_file}" dove_model_hash)
    string(SUBSTRING "${dove_model_hash}" 0 8 dove_model_tag)
    target_compile_definitions(${COMPONENT_LIB} PRIVATE DOVE_COLLECTION=1 DOVE_MODEL_TAG=0x${dove_model_tag})
endif()
