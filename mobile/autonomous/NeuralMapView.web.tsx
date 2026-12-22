import React from "react";

import { NEURAL_PAGE_URL } from "./status";

type Props = { reloadKey: number; selectedId: string | null; onSelect: (id: string) => void };

// Web export (CI and the browser preview): the page in an iframe. A cross-origin
// iframe cannot be linked to the native list, so it keeps its own panels here.
export default function NeuralMapView({ reloadKey }: Props) {
  return React.createElement("iframe", {
    key: reloadKey,
    src: NEURAL_PAGE_URL,
    title: "Solaceo's mind: the live Solaceo Autonomous brain",
    style: { border: 0, width: "100%", height: "100%", background: "#030714" },
    referrerPolicy: "no-referrer",
  });
}
