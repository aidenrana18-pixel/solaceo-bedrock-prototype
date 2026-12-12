import React from "react";

import { NEURAL_PAGE_URL } from "./status";

// Web export (used in CI and the browser preview): the same page in an iframe.
export default function NeuralMapView({ reloadKey }: { reloadKey: number }) {
  return React.createElement("iframe", {
    key: reloadKey,
    src: NEURAL_PAGE_URL,
    title: "Solaceo Autonomous neural map",
    style: { border: 0, width: "100%", height: "100%", background: "#030714" },
    referrerPolicy: "no-referrer",
  });
}
