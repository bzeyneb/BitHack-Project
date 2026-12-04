import { Route } from "react-router-dom";
import Inscription from "./M4/Inscription";
import MonInscription from "./M4/MonInscription";
import Pointage from "./M5/Pointage";
import Verification from "./M5/Verification";
import VerificationInscription from "./M5/VerificationInscription";
import Rejoindre from "./M4/Rejoindre";

export const routesM4M5 = [
  <Route key="inscription" path="/inscription" element={<Inscription />} />,
  <Route key="mon-inscription" path="/mon-inscription" element={<MonInscription />} />,
  <Route key="mon-inscription-ref" path="/mon-inscription/:reference" element={<MonInscription />} />,
  <Route key="pointage" path="/pointage" element={<Pointage />} />,
  <Route key="verifier" path="/verifier/:code" element={<Verification />} />,
  <Route key="verifier-inscription" path="/verifier-inscription/:reference" element={<VerificationInscription />} />,
    <Route key="rejoindre" path="/rejoindre/:token" element={<Rejoindre />} />,
];