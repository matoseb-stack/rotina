# Incluído pelo CMake do chiaki-ng (ver instalar.sh). Acrescenta o nosso programa ao projeto deles,
# para aproveitar as dependências que eles já localizam.
set(TELA_DIR "${CMAKE_CURRENT_LIST_DIR}")

function(tela_ps5_alvos)
	find_package(PkgConfig REQUIRED)
	pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)
	add_executable(tela-ps5 "${TELA_DIR}/tela.c")
	add_executable(tela-ps5-teste EXCLUDE_FROM_ALL "${TELA_DIR}/teste.c")
	foreach(alvo tela-ps5 tela-ps5-teste)
		target_compile_options(${alvo} PRIVATE -Wall -Wextra -ffunction-sections)
		target_link_libraries(${alvo} PRIVATE chiaki-lib PkgConfig::SDL2)
		target_link_options(${alvo} PRIVATE -Wl,--gc-sections -s)
	endforeach()
endfunction()

cmake_language(DEFER CALL tela_ps5_alvos)
