idf_component_register(SRCS "main.c" "pump.c" "wake.cpp" EMBED_FILES "wake.tflite" INCLUDE_DIRS "." PRIV_REQUIRES esp_driver_i2s esp_driver_gpio esp_timer esp_psram)
