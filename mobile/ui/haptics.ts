import { Platform } from "react-native";
import * as Haptics from "expo-haptics";

export function hapticSelection(): void {
  if (Platform.OS === "web") return;
  try {
    void Haptics.selectionAsync();
  } catch {
    // Ignore when native module is unavailable in host builds
  }
}

export function hapticLight(): void {
  if (Platform.OS === "web") return;
  try {
    void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);
  } catch {
    // Ignore
  }
}

export function hapticMedium(): void {
  if (Platform.OS === "web") return;
  try {
    void Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Medium);
  } catch {
    // Ignore
  }
}

export function hapticSuccess(): void {
  if (Platform.OS === "web") return;
  try {
    void Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);
  } catch {
    // Ignore
  }
}
