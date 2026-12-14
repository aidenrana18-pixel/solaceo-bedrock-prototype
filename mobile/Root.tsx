import React from "react";
import { ActivityIndicator, StatusBar, StyleSheet, View } from "react-native";
import { useFonts } from "expo-font";
import { InstrumentSerif_400Regular } from "@expo-google-fonts/instrument-serif/400Regular";
import { InstrumentSerif_400Regular_Italic } from "@expo-google-fonts/instrument-serif/400Regular_Italic";
import { Newsreader_300Light } from "@expo-google-fonts/newsreader/300Light";
import { Newsreader_300Light_Italic } from "@expo-google-fonts/newsreader/300Light_Italic";
import { Newsreader_400Regular } from "@expo-google-fonts/newsreader/400Regular";
import { Newsreader_400Regular_Italic } from "@expo-google-fonts/newsreader/400Regular_Italic";
import { Inter_400Regular } from "@expo-google-fonts/inter/400Regular";
import { Inter_500Medium } from "@expo-google-fonts/inter/500Medium";
import { Inter_600SemiBold } from "@expo-google-fonts/inter/600SemiBold";

import SolaceoLiquidGlassApp from "./ui/SolaceoLiquidGlassApp";
import { ThemeProvider } from "./ui/theme";

export default function Root() {
  const [fontsLoaded] = useFonts({
    InstrumentSerif_400Regular,
    InstrumentSerif_400Regular_Italic,
    Newsreader_300Light,
    Newsreader_300Light_Italic,
    Newsreader_400Regular,
    Newsreader_400Regular_Italic,
    Inter_400Regular,
    Inter_500Medium,
    Inter_600SemiBold,
  });

  if (!fontsLoaded) {
    return (
      <View style={[styles.fill, styles.center]}>
        <ActivityIndicator color="#A98C79" />
      </View>
    );
  }

  return (
    <ThemeProvider>
      <View style={styles.fill}>
        <StatusBar barStyle="dark-content" />
        <SolaceoLiquidGlassApp />
      </View>
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  fill: { flex: 1, backgroundColor: "#F7F3EE" },
  center: { alignItems: "center", justifyContent: "center" },
});
