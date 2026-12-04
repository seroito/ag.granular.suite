# Externals rebuilt for Max 9 (ag.granular.suite fork)
#
# randdist (CNMAT, John MacCallum) -> macOS universal randdist.mxo, built by
# .github/workflows/build-randdist.yml. Needs GSL as static libraries (libgsl.a, libgslcblas.a);
# externals/build-gsl.sh builds them.
#
#   git submodule update --init
#   externals/build-gsl.sh build/gsl                          # macOS: universal arm64 + x86_64
#   cmake -S externals -B build/externals -DGSL_ROOT=build/gsl/universal \
#         -DCMAKE_OSX_ARCHITECTURES="arm64;x86_64"
#   cmake --build build/externals --config Release
#
# The external ends up in build/externals/package/randdist.

cmake_minimum_required(VERSION 3.19)

if (NOT DEFINED CMAKE_OSX_DEPLOYMENT_TARGET)
	set(CMAKE_OSX_DEPLOYMENT_TARGET "11.0" CACHE STRING "Minimum macOS version")
endif ()

project(ag_granular_suite_externals LANGUAGES C)

set(C74_SUPPORT_DIR "${CMAKE_CURRENT_SOURCE_DIR}/max-sdk-base/c74support")
if (NOT EXISTS "${C74_SUPPORT_DIR}/max-includes/ext.h")
	message(FATAL_ERROR "Max SDK not found at ${C74_SUPPORT_DIR}. Run: git submodule update --init")
endif ()

set(GSL_ROOT "" CACHE PATH "Prefix of a static GSL build (include/gsl, lib/libgsl.a, lib/libgslcblas.a)")
if (NOT EXISTS "${GSL_ROOT}/include/gsl/gsl_randist.h" OR NOT EXISTS "${GSL_ROOT}/lib/libgsl.a")
	message(FATAL_ERROR "Static GSL not found under GSL_ROOT='${GSL_ROOT}'. Run externals/build-gsl.sh")
endif ()

set(PACKAGE_DIR "${CMAKE_BINARY_DIR}/package")

add_subdirectory(randdist)
