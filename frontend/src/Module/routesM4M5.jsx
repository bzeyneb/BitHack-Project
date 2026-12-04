import { Route } from "react-router-dom";
import Inscription from "./M4/Inscription";
import MonInscription from "./M4/MonInscription";
import Rejoindre from "./M4/Rejoindre";
import Editions from "./M6/Editions";
import Pointage from "./M5/Pointage";
import Verification from "./M5/Verification";
import VerificationInscription from "./M5/VerificationInscription";
import VerificationAttestation from "./M5/VerificationAttestation";
import ListeAttente from "./M4/ListeAttente";

export const routesM4M5 = [
  <Route key="inscription" path="/inscription" element={<Inscription />} />,
  <Route key="mon-inscription" path="/mon-inscription" element={<MonInscription />} />,
  <Route key="mon-inscription-ref" path="/mon-inscription/:reference" element={<MonInscription />} />,
  <Route key="rejoindre" path="/rejoindre/:token" element={<Rejoindre />} />,
  <Route key="editions" path="/editions" element={<Editions />} />,
  <Route key="pointage" path="/pointage" element={<Pointage />} />,
  <Route key="verifier" path="/verifier/:code" element={<Verification />} />,
  <Route key="verifier-inscription" path="/verifier-inscription/:reference" element={<VerificationInscription />} />,
  <Route key="verifier-attestation" path="/verifier-attestation/:code" element={<VerificationAttestation />} />,
  <Route key="liste-attente" path="/liste-attente" element={<ListeAttente />} />,
];