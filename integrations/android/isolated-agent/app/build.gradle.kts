plugins {
    id("com.android.application")
}

android {
    namespace = "io.termoose.isolatedbridge"
    compileSdk = 36

    defaultConfig {
        applicationId = "io.termoose.isolatedbridge"
        minSdk = 29
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildTypes {
        debug {
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
        }
        release {
            isMinifyEnabled = false
        }
    }
}
