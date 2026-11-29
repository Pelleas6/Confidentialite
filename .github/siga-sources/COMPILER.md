# Compiler Game OverTime SIGA 1.0.2

Le projet Android comprend le lecteur Java et C++, les ressources, libchdr et les sources des trois moteurs avec leurs dépendances. REVISIONS.txt indique les versions intégrées. Les notices du lecteur, des moteurs, des photographies et des SDK sont dans app/src/main/assets/licences.

Utilisez Linux, un JDK 17, Android SDK Platform 36, le NDK 28.2.13676358, CMake 3.22.1, Ninja et readelf. ANDROID_HOME doit désigner le SDK Android. Les dépendances Gradle et les SDK publics Google sont téléchargés au premier assemblage.

Depuis le répertoire contenant gradlew, compilez les moteurs pour chaque architecture dans un dossier de travail neuf. Le script local utilise les sources décompressées de cette archive et reprend les options de compilation de ci/build-core.sh. Flycast conserve ses symboles jusqu’au conditionnement Android.

```bash
set -eu
export SIGA_CORE_SOURCES="$PWD/cores"
for abi in arm64-v8a x86_64; do
  for core in genesis_plus_gx yabause flycast; do
    work=$(mktemp -d)
    RUNNER_TEMP="$work" bash ci/build-local-core.sh "$core" "$abi"
    rm -rf "$work"
  done
  mkdir -p "app/src/main/jniLibs/$abi"
  cp native/"$abi"/*.so "app/src/main/jniLibs/$abi/"
done
./gradlew :app:assembleDebug :app:bundleRelease
```

L’APK de développement s’installe sur un appareil de test. Pour distribuer un nouveau binaire, utilisez votre propre signature. Le texte des licences précise les conditions de redistribution de chaque composant.
