import { Route } from "react-router-dom";
import Inscription from "./M4/Inscription";
import Pointage from "./M5/Pointage";
import Verification from "./M5/Verification";
import VerificationInscription from "./M5/VerificationInscription";

// Routes des modules M4 et M5.
// Utilisation dans App.jsx : <Routes>{routesM4M5}</Routes>
export const routesM4M5 = [
  <Route key="inscription" path="/inscription" element={<Inscription />} />,
  <Route key="pointage" path="/pointage" element={<Pointage />} />,
  <Route key="verifier" path="/verifier/:code" element={<Verification />} />,
  <Route key="verifier-inscription" path="/verifier-inscription/:reference" element={<VerificationInscription />} />,
];