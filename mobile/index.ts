import { registerRootComponent } from "expo";
import * as WebBrowser from "expo-web-browser";

import Root from "./Root";

// On web, the sign-in popup lands back here; this hands its result to the opener.
WebBrowser.maybeCompleteAuthSession();

registerRootComponent(Root);
