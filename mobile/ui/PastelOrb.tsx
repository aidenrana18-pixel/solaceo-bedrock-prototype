import React, { useEffect, useRef } from "react";
import { AccessibilityInfo, Animated, Easing, StyleSheet, View } from "react-native";

// Recreates `.pastel-mini-orb` natively using layered translucent color fields
// and a subtle hardware-accelerated vertical float (respects Reduced Motion).
export default function PastelOrb({ size = 28, float = true }: { size?: number; float?: boolean }) {
  const y = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    if (!float) return;
    let active = true;
    let anim: Animated.CompositeAnimation | null = null;
    void AccessibilityInfo.isReduceMotionEnabled().then((reduced) => {
      if (!active || reduced) return;
      anim = Animated.loop(
        Animated.sequence([
          Animated.timing(y, { toValue: -3, duration: 2000, easing: Easing.inOut(Easing.ease), useNativeDriver: true }),
          Animated.timing(y, { toValue: 0, duration: 2000, easing: Easing.inOut(Easing.ease), useNativeDriver: true }),
        ])
      );
      anim.start();
    });
    return () => {
      active = false;
      anim?.stop();
    };
  }, [float, y]);

  const radius = size / 2;
  return (
    <Animated.View
      accessible={false}
      style={[
        styles.shadowWrap,
        {
          width: size,
          height: size,
          borderRadius: radius,
          transform: [{ translateY: y }],
        },
      ]}
    >
      <View
        style={[
          styles.orb,
          {
            width: size,
            height: size,
            borderRadius: radius,
          },
        ]}
      >
        <View
          style={[
            styles.layer,
            {
              width: size * 0.86,
              height: size * 0.86,
              borderRadius: radius,
              backgroundColor: "rgba(216, 245, 255, 0.85)",
              right: -size * 0.08,
              bottom: -size * 0.06,
            },
          ]}
        />
        <View
          style={[
            styles.layer,
            {
              width: size * 0.72,
              height: size * 0.72,
              borderRadius: radius,
              backgroundColor: "rgba(255, 228, 242, 0.9)",
              left: size * 0.06,
              top: size * 0.05,
            },
          ]}
        />
        <View
          style={[
            styles.layer,
            {
              width: size * 0.42,
              height: size * 0.36,
              borderRadius: radius,
              backgroundColor: "rgba(255, 255, 255, 0.95)",
              left: size * 0.14,
              top: size * 0.12,
            },
          ]}
        />
      </View>
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  shadowWrap: {
    shadowColor: "#9B82AF",
    shadowOpacity: 0.28,
    shadowRadius: 10,
    shadowOffset: { width: 0, height: 5 },
    elevation: 4,
  },
  orb: {
    backgroundColor: "#E6DCFF",
    overflow: "hidden",
    borderWidth: 0.75,
    borderColor: "rgba(255, 255, 255, 0.85)",
  },
  layer: {
    position: "absolute",
  },
});
