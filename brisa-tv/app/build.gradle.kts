import java.util.Properties

plugins {
    id("com.android.application")
}

// A chave de assinatura fica fora do repositório (que é público). Sem ela, o
// release sai sem assinatura; veja "Gerar o APK" no README.
val assinatura = Properties().apply {
    val arquivo = rootProject.file("assinatura.properties")
    if (arquivo.exists()) arquivo.inputStream().use { load(it) }
}

android {
    namespace = "br.com.rotina.brisatv"
    compileSdk = 35

    defaultConfig {
        applicationId = "br.com.rotina.brisatv"
        minSdk = 21
        targetSdk = 35
        versionCode = 4
        versionName = "1.3"
    }

    signingConfigs {
        if (assinatura.containsKey("arquivo")) {
            create("release") {
                storeFile = rootProject.file(assinatura.getProperty("arquivo"))
                storePassword = assinatura.getProperty("senha")
                keyAlias = assinatura.getProperty("apelido")
                keyPassword = assinatura.getProperty("senha")
            }
        }
    }

    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.findByName("release")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    testOptions {
        unitTests.isIncludeAndroidResources = true
        unitTests.all { it.systemProperty("telas", rootProject.file("docs/v${defaultConfig.versionName}").path) }
    }
}

// O app em si não usa nenhuma biblioteca: menos peso em TV Box fraca.
dependencies {
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.robolectric:robolectric:4.14.1")
}
