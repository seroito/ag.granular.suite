# randdist 2.1.6 from CNMAT-Externs src/randdist (commit 400fd3b4), linked statically against GSL.
# The Max SDK scripts name the project after this folder and make a .mxo bundle on macOS
# (ad-hoc signed) or a .mxe64 on Windows.

set(C74_LIBRARY_OUTPUT_DIRECTORY "${PACKAGE_DIR}/randdist")
include(${CMAKE_CURRENT_SOURCE_DIR}/../max-sdk-base/script/max-pretarget.cmake)

# CNMAT's version.h wants current_version.h, which CNMAT's Makefile writes from `git describe`
string(TIMESTAMP BUILD_DATE "%Y-%m-%d" UTC)
file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/generated/current_version.h"
	"#define CNMAT_EXT_VERSION \"randdist 2.1.6, ag.granular.suite fork build\"\n"
	"#define CNMAT_EXT_COMPILE_DATE \"${BUILD_DATE}\"\n")

add_library(${PROJECT_NAME} MODULE randdist.c libranddist.c)

target_include_directories(${PROJECT_NAME} PRIVATE
	${C74_INCLUDES}
	"${CMAKE_CURRENT_SOURCE_DIR}"
	"${CMAKE_CURRENT_BINARY_DIR}/generated"
	"${GSL_ROOT}/include")

target_link_libraries(${PROJECT_NAME} PRIVATE
	"${GSL_ROOT}/lib/libgsl.a"
	"${GSL_ROOT}/lib/libgslcblas.a")

# libranddist.h defines its t_symbol *ps_* globals in the header (tentative definitions in both .c
# files); GCC >= 10 and Clang >= 11 default to -fno-common and then fail to link.
if (NOT MSVC)
	target_compile_options(${PROJECT_NAME} PRIVATE -fcommon)
endif ()

if (APPLE)
	# Values for max-sdk-base's Info.plist.in
	set(AUTHOR_DOMAIN "edu.berkeley.cnmat")
	set(BUNDLE_IDENTIFIER "randdist")
	set(PACKAGE_VERSION "2.1.6")
	set(COPYRIGHT_STRING "Copyright (c) 2006-13 Regents of the University of California. GSL: GPL-3.0-or-later")
	set(EXCLUDE_FROM_COLLECTIVES "no")
	set(GIT_VERSION_TAG "2.1.6")
	# old CNMAT code: do not let newer clang turn these into errors
	target_compile_options(${PROJECT_NAME} PRIVATE
		-Wno-error=implicit-function-declaration -Wno-error=incompatible-pointer-types
		-Wno-error=int-conversion)
endif ()

include(${CMAKE_CURRENT_SOURCE_DIR}/../max-sdk-base/script/max-posttarget.cmake)
