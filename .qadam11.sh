#!/usr/bin/env bash
set -e

ROOT=/opt/soqit-app

echo "==== 1. proguard-rules.pro — Gson + OkHttp + model'lar uchun ===="
cat > $ROOT/app/proguard-rules.pro <<'EOF'
# ── Soqit ProGuard / R8 rules ──────────────────────────────

# Modellar — Gson reflection ishlatadi, field nomlari saqlanishi shart
-keep class uz.soqit.app.model.** { *; }

# Application class — Manifest'da nomi bilan ko'rsatilgan
-keep class uz.soqit.app.SoqitApp { *; }

# View binding — kerak bo'lganda
-keep class uz.soqit.app.databinding.** { *; }

# Gson uchun
-keepattributes Signature
-keepattributes *Annotation*
-keepattributes EnclosingMethod
-keepattributes InnerClasses
-keep class com.google.gson.reflect.TypeToken { *; }
-keep class * extends com.google.gson.reflect.TypeToken
-keepclassmembers,allowobfuscation class * {
    @com.google.gson.annotations.SerializedName <fields>;
}

# OkHttp / Okio
-dontwarn okhttp3.**
-dontwarn okio.**
-dontwarn javax.annotation.**
-keepclassmembers class okhttp3.** { *; }

# Glide (consumer rules embedded, lekin xatosizlik uchun)
-keep public class * extends com.bumptech.glide.module.AppGlideModule
-keep class * extends com.bumptech.glide.AppGlideModule { <init>(...); }
-keep public enum com.bumptech.glide.load.ImageHeaderParser$** { **[] $VALUES; public *; }

# Lottie
-keep class com.airbnb.lottie.** { *; }
-dontwarn com.airbnb.lottie.**

# CircleImageView
-keep class de.hdodenhof.circleimageview.** { *; }

# Native methods
-keepclasseswithmembernames class * {
    native <methods>;
}

# Custom views (activity/fragment/view classes referenced from XML)
-keepclasseswithmembers class * {
    public <init>(android.content.Context, android.util.AttributeSet);
}
-keepclasseswithmembers class * {
    public <init>(android.content.Context, android.util.AttributeSet, int);
}

# Enum'lar
-keepclassmembers enum * {
    public static **[] values();
    public static ** valueOf(java.lang.String);
}

# Parcelable
-keepclassmembers class * implements android.os.Parcelable {
    public static final android.os.Parcelable$Creator CREATOR;
}

# Stack trace o'qilishi uchun
-keepattributes SourceFile,LineNumberTable
-renamesourcefileattribute SourceFile
EOF

echo ""
echo "==== 2. app/build.gradle — release minify + shrink + sign ===="
cat > $ROOT/app/build.gradle <<'EOF'
plugins {
    id 'com.android.application'
}

android {
    namespace 'uz.soqit.app'
    compileSdk 34

    defaultConfig {
        applicationId "uz.soqit.app"
        minSdk 24
        targetSdk 34
        versionCode 1
        versionName "0.10.0"

        resourceConfigurations += ['uz', 'ru', 'en']
        buildConfigField "String", "API_URL", "\"https://soqit.uz\""
    }

    buildTypes {
        debug {
            // debug — minify yo'q, tezroq build
        }
        release {
            minifyEnabled true
            shrinkResources true
            // Release uchun debug-keystore bilan sign qilamiz (Play Store uchun
            // alohida keystore yaratish kerak — keyin)
            signingConfig signingConfigs.debug
            proguardFiles getDefaultProguardFile('proguard-android-optimize.txt'), 'proguard-rules.pro'
        }
    }

    compileOptions {
        sourceCompatibility JavaVersion.VERSION_11
        targetCompatibility JavaVersion.VERSION_11
    }

    buildFeatures {
        viewBinding true
        buildConfig true
    }
}

dependencies {
    implementation 'androidx.appcompat:appcompat:1.6.1'
    implementation 'com.google.android.material:material:1.11.0'
    implementation 'androidx.constraintlayout:constraintlayout:2.1.4'
    implementation 'androidx.recyclerview:recyclerview:1.3.2'
    implementation 'androidx.viewpager2:viewpager2:1.0.0'
    implementation 'androidx.swiperefreshlayout:swiperefreshlayout:1.1.0'

    // Network
    implementation 'com.squareup.okhttp3:okhttp:4.12.0'
    implementation 'com.squareup.okhttp3:logging-interceptor:4.12.0'
    implementation 'com.google.code.gson:gson:2.10.1'

    // Image
    implementation 'com.github.bumptech.glide:glide:4.16.0'
    implementation 'de.hdodenhof:circleimageview:3.1.0'

    // Animation
    implementation 'com.airbnb.android:lottie:6.3.0'
}
EOF

echo ""
echo "==== 3. Release build (R8 minify + resource shrink) ===="
cd $ROOT
/opt/gradle-8.2/bin/gradle :app:assembleRelease --no-daemon --console=plain --warning-mode=summary 2>&1 | tail -20

echo ""
echo "==== 4. APK ulchamlari ===="
ls -lh $ROOT/app/build/outputs/apk/debug/app-debug.apk 2>/dev/null
ls -lh $ROOT/app/build/outputs/apk/release/*.apk 2>/dev/null
