/** Route wrapper for the about screen. */

import { settingsClient } from "./client";
import { AboutScreen } from "./AboutScreen";

export function AboutPage() {
  return <AboutScreen client={settingsClient} />;
}
