# DJI MSDK V5 keep rules. Debug builds (used for testing) don't minify, but
# release builds need these so the secneo-protected classes survive shrinking.
-keep class com.secneo.** { *; }
-keep class dji.** { *; }
-keep class com.dji.** { *; }
-keep class sdk.** { *; }
-keepclassmembers class * { @dji.** *; }
-dontwarn dji.**
-dontwarn com.dji.**
