plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
android {
    namespace = "app.eldermode"
    compileSdk = 34
    defaultConfig {
        applicationId = "app.eldermode"
        minSdk = 26
        targetSdk = 34
        versionCode = 1
        versionName = "0.1"
        // Where the Brain lives. 127.0.0.1 works over USB with `adb reverse tcp:8787 tcp:8787`,
        // which keeps working while Wi-Fi is off (the Wi-Fi Task turns it off on purpose).
        buildConfigField("String", "BRAIN_URL", "\"${System.getenv("BRAIN_URL") ?: "http://127.0.0.1:8787"}\"")
        // BRAIN_KEY (30 Nov): the family Brain's key, built in so nobody types it. Empty = an open Brain (docker, no keys).
        buildConfigField("String", "BRAIN_KEY", "\"${System.getenv("BRAIN_KEY") ?: ""}\"")
    }
    buildFeatures { buildConfig = true }
    buildTypes { release { isMinifyEnabled = false; signingConfig = signingConfigs.getByName("debug") } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
// Build 11 (Codex round 4): the privacy rules get real unit tests on the JVM. org.json here is the real library
// (Android's own is a stub in unit tests), so the same JSON code runs in the test as on the phone.
dependencies {
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
