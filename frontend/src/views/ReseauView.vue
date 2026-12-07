<template>
  <section class="card">
    <h1>Réseau routier fictif</h1>
    <p class="muted">
      Points et tronçons du graphe (inspiré de Douala). Données fictives.
      <span v-if="!peutModifier">Lecture seule pour votre rôle.</span>
    </p>

    <div v-if="message" class="alert-error" role="alert">{{ message }}</div>
    <div v-if="info" class="info" role="status">{{ info }}</div>

    <!-- ===== Points ===== -->
    <h2>Points routiers ({{ points.length }})</h2>

    <form v-if="peutModifier" class="ligne" @submit.prevent="ajouterPoint">
      <input v-model.trim="formPoint.nom" class="input" placeholder="Nom" required />
      <input v-model.trim="formPoint.quartier" class="input" placeholder="Quartier" required />
      <input v-model.trim="formPoint.repere" class="input" placeholder="Point de repère" />
      <button type="submit" class="btn btn-primary btn-sm">Ajouter le point</button>
    </form>

    <div class="table-responsive">
      <table class="table">
        <thead>
          <tr>
            <th>Nom</th>
            <th>Quartier</th>
            <th>Repère</th>
            <th v-if="peutModifier">Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="p in points" :key="p.id">
            <td>{{ p.nom }}</td>
            <td>{{ p.quartier }}</td>
            <td>{{ p.repere }}</td>
            <td v-if="peutModifier">
              <button class="btn btn-secondary btn-sm" @click="retirerPoint(p)">Supprimer</button>
            </td>
          </tr>
          <tr v-if="!points.length">
            <td colspan="4" class="muted">Aucun point.</td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- ===== Tronçons ===== -->
    <h2>Tronçons ({{ troncons.length }})</h2>

    <div class="ligne">
      <label for="filtre-ferme">Afficher :</label>
      <select id="filtre-ferme" v-model="filtreFerme" class="select" @change="chargerTroncons">
        <option value="">Tous les tronçons</option>
        <option value="true">Fermés uniquement</option>
        <option value="false">Ouverts uniquement</option>
      </select>
    </div>

    <form v-if="peutModifier" class="grille" @submit.prevent="ajouterTroncon">
      <select v-model.number="formTroncon.origine" class="select" required>
        <option disabled value="">Origine</option>
        <option v-for="p in points" :key="p.id" :value="p.id">{{ p.nom }}</option>
      </select>
      <select v-model.number="formTroncon.destination" class="select" required>
        <option disabled value="">Destination</option>
        <option v-for="p in points" :key="p.id" :value="p.id">{{ p.nom }}</option>
      </select>
      <input v-model.number="formTroncon.distance_km" type="number" step="0.1" class="input" placeholder="Distance (km)" required />
      <input v-model.number="formTroncon.duree_base_min" type="number" step="0.1" class="input" placeholder="Durée de base (min)" required />
      <select v-model="formTroncon.congestion" class="select">
        <option v-for="c in congestions" :key="c.valeur" :value="c.valeur">{{ c.libelle }}</option>
      </select>
      <select v-model="formTroncon.etat_route" class="select">
        <option v-for="e in etats" :key="e.valeur" :value="e.valeur">{{ e.libelle }}</option>
      </select>
      <label><input v-model="formTroncon.praticable_moto" type="checkbox" /> Moto</label>
      <label><input v-model="formTroncon.praticable_vehicule_leger" type="checkbox" /> Véhicule léger</label>
      <label><input v-model="formTroncon.double_sens" type="checkbox" /> Double sens</label>
      <button type="submit" class="btn btn-primary btn-sm">Ajouter le tronçon</button>
    </form>

    <div class="table-responsive">
      <table class="table">
        <thead>
          <tr>
            <th>Tronçon</th>
            <th>Distance</th>
            <th>Durée base</th>
            <th>Congestion</th>
            <th>État</th>
            <th>Moto</th>
            <th>Véh. léger</th>
            <th>Statut</th>
            <th v-if="peutModifier">Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="t in troncons" :key="t.id" :class="{ ferme: t.est_ferme }">
            <td>{{ t.libelle }}</td>
            <td>{{ t.distance_km }} km</td>
            <td>{{ t.duree_base_min }} min</td>
            <td>
              <select
                v-if="peutModifier"
                class="select select-sm"
                :value="t.congestion"
                @change="changerCongestion(t, $event.target.value)"
              >
                <option v-for="c in congestions" :key="c.valeur" :value="c.valeur">{{ c.libelle }}</option>
              </select>
              <span v-else>{{ libelleCongestion(t.congestion) }}</span>
            </td>
            <td>{{ libelleEtat(t.etat_route) }}</td>
            <td>{{ t.praticable_pour.moto ? "Oui" : "Non" }}</td>
            <td>{{ t.praticable_pour.vehicule_leger ? "Oui" : "Non" }}</td>
            <td>
              <span class="badge" :class="t.est_ferme ? 'badge-danger' : 'badge-success'">
                {{ t.est_ferme ? "Fermé" : "Ouvert" }}
              </span>
            </td>
            <td v-if="peutModifier">
              <button class="btn btn-secondary btn-sm" @click="basculerFermeture(t)">
                {{ t.est_ferme ? "Rouvrir" : "Fermer" }}
              </button>
              <button class="btn btn-secondary btn-sm" @click="retirerTroncon(t)">Supprimer</button>
            </td>
          </tr>
          <tr v-if="!troncons.length">
            <td colspan="9" class="muted">Aucun tronçon.</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, reactive, ref } from "vue";
import { extractApiError } from "../services/api";
import {
  creerPoint,
  creerTroncon,
  fermerTroncon,
  getPoints,
  getTroncons,
  modifierTroncon,
  rouvrirTroncon,
  supprimerPoint,
  supprimerTroncon,
} from "../services/reseauService";
import { useAuth } from "../stores/auth";

const { role } = useAuth();
// Confort d'affichage uniquement : le vrai contrôle des droits est fait côté serveur.
const peutModifier = computed(() => ["admin", "gestionnaire"].includes(role.value));

const congestions = [
  { valeur: "fluide", libelle: "Fluide" },
  { valeur: "moderee", libelle: "Modérée" },
  { valeur: "forte", libelle: "Forte" },
];
const etats = [
  { valeur: "bon", libelle: "Bon état" },
  { valeur: "degrade", libelle: "Dégradé" },
  { valeur: "tres_degrade", libelle: "Très dégradé" },
  { valeur: "impraticable", libelle: "Impraticable" },
];
const libelleCongestion = (v) => congestions.find((c) => c.valeur === v)?.libelle ?? v;
const libelleEtat = (v) => etats.find((e) => e.valeur === v)?.libelle ?? v;

const points = ref([]);
const troncons = ref([]);
const filtreFerme = ref("");
const message = ref("");
const info = ref("");

const formPoint = reactive({ nom: "", quartier: "", repere: "" });
const formTroncon = reactive({
  origine: "",
  destination: "",
  distance_km: null,
  duree_base_min: null,
  congestion: "fluide",
  etat_route: "bon",
  praticable_moto: true,
  praticable_vehicule_leger: true,
  double_sens: true,
});

function afficherErreur(err) {
  const e = extractApiError(err);
  const detail =
    e.details && typeof e.details === "object" ? Object.values(e.details).flat().join(" ") : "";
  message.value = detail ? `${e.message} ${detail}` : e.message;
  info.value = "";
}

function afficherInfo(texte) {
  info.value = texte;
  message.value = "";
}

async function chargerPoints() {
  points.value = await getPoints();
}

async function chargerTroncons() {
  try {
    troncons.value = await getTroncons({ est_ferme: filtreFerme.value });
  } catch (err) {
    afficherErreur(err);
  }
}

async function charger() {
  try {
    await Promise.all([chargerPoints(), chargerTroncons()]);
  } catch (err) {
    afficherErreur(err);
  }
}

async function ajouterPoint() {
  try {
    await creerPoint({ ...formPoint });
    Object.assign(formPoint, { nom: "", quartier: "", repere: "" });
    await chargerPoints();
    afficherInfo("Point ajouté.");
  } catch (err) {
    afficherErreur(err);
  }
}

async function retirerPoint(p) {
  if (!window.confirm(`Supprimer le point ${p.nom} et ses tronçons ?`)) return;
  try {
    await supprimerPoint(p.id);
    await charger();
    afficherInfo("Point supprimé.");
  } catch (err) {
    afficherErreur(err);
  }
}

async function ajouterTroncon() {
  try {
    await creerTroncon({ ...formTroncon });
    Object.assign(formTroncon, { distance_km: null, duree_base_min: null });
    await chargerTroncons();
    afficherInfo("Tronçon ajouté.");
  } catch (err) {
    afficherErreur(err);
  }
}

async function basculerFermeture(t) {
  try {
    if (t.est_ferme) {
      await rouvrirTroncon(t.id);
      afficherInfo(`Tronçon ${t.libelle} rouvert. Relancez le calcul d'itinéraire.`);
    } else {
      await fermerTroncon(t.id);
      afficherInfo(`Tronçon ${t.libelle} fermé. Relancez le calcul d'itinéraire.`);
    }
    await chargerTroncons();
  } catch (err) {
    afficherErreur(err);
  }
}

async function changerCongestion(t, valeur) {
  try {
    await modifierTroncon(t.id, { congestion: valeur });
    await chargerTroncons();
    afficherInfo(`Congestion de ${t.libelle} mise à jour.`);
  } catch (err) {
    afficherErreur(err);
    await chargerTroncons();
  }
}

async function retirerTroncon(t) {
  if (!window.confirm(`Supprimer le tronçon ${t.libelle} ?`)) return;
  try {
    await supprimerTroncon(t.id);
    await chargerTroncons();
    afficherInfo("Tronçon supprimé.");
  } catch (err) {
    afficherErreur(err);
  }
}

onMounted(charger);
</script>

<style scoped>
.muted {
  color: var(--muted);
}
.info {
  background: #dcfce7;
  border: 1px solid #86efac;
  border-radius: 8px;
  padding: 0.5rem 0.75rem;
  margin: 0.75rem 0;
}
.ligne {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem;
  margin: 0.75rem 0;
}
.grille {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 0.5rem;
  align-items: center;
  margin: 0.75rem 0 1rem;
}
.table {
  width: 100%;
  border-collapse: collapse;
}
.table th,
.table td {
  text-align: left;
  padding: 0.4rem 0.5rem;
  border-bottom: 1px solid #e2e8f0;
}
.ferme {
  background: var(--danger-bg);
}
.btn-sm {
  padding: 0.3rem 0.7rem;
  font-size: 0.84rem;
}
.select-sm {
  padding: 0.2rem 0.4rem;
}
</style>