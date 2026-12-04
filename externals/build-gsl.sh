#!/usr/bin/env bash
# Builds GSL 2.8 as static libraries for randdist.
#
#   externals/build-gsl.sh OUTDIR
#
# macOS: one build per architecture (arm64, x86_64), joined with lipo into OUTDIR/universal.
# Other systems: one native build into OUTDIR/universal (only for test-compiling).
# GSL is GPL-3.0-or-later, so a randdist linked against it is distributed under the GPL.
set -euo pipefail

GSL_VERSION=2.8
GSL_SHA256=6a99eeed15632c6354895b1dd542ed5a855c0f15d9ad1326c6fe2b2c9e423190
OUT=$(mkdir -p "$1" && cd "$1" && pwd)
MACOS_MIN=${MACOSX_DEPLOYMENT_TARGET:-11.0}
JOBS=$(getconf _NPROCESSORS_ONLN 2>/dev/null || echo 2)

cd "$OUT"
if [ ! -f "gsl-$GSL_VERSION.tar.gz" ]; then
	curl -sSfL -o "gsl-$GSL_VERSION.tar.gz" "https://ftp.gnu.org/gnu/gsl/gsl-$GSL_VERSION.tar.gz"
fi
echo "$GSL_SHA256  gsl-$GSL_VERSION.tar.gz" | shasum -a 256 -c -

build() {  # build NAME [configure args...]
	local name=$1; shift
	rm -rf "src-$name" && mkdir "src-$name"
	tar -xzf "gsl-$GSL_VERSION.tar.gz" -C "src-$name" --strip-components 1
	(cd "src-$name" && ./configure --prefix="$OUT/$name" --disable-shared --enable-static \
		--disable-dependency-tracking "$@" >configure.log && make -j"$JOBS" >make.log && make install >install.log)
}

if [ "$(uname)" = Darwin ]; then
	for arch in arm64 x86_64; do
		CFLAGS="-O2 -arch $arch -mmacosx-version-min=$MACOS_MIN" \
			build "$arch" --host="$([ $arch = arm64 ] && echo aarch64 || echo x86_64)-apple-darwin"
	done
	rm -rf universal && mkdir -p universal/lib
	cp -R arm64/include universal/
	for lib in libgsl.a libgslcblas.a; do
		lipo -create arm64/lib/$lib x86_64/lib/$lib -output universal/lib/$lib
		lipo -info universal/lib/$lib
	done
else
	CFLAGS="-O2 -fPIC" build universal
fi
