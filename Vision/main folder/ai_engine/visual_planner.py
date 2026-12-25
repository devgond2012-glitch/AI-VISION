"""Curated 3D scene catalog and multimodal visual planning for VISION AI."""

from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional


@dataclass(frozen=True)
class Scene3DHotspot:
    id: str
    label: str
    summary: str
    step: int


@dataclass(frozen=True)
class Scene3DSpec:
    id: str
    title: str
    domain: str
    description: str
    disclaimer: str
    keywords: List[str]
    hotspots: List[Scene3DHotspot] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "title": self.title,
            "domain": self.domain,
            "description": self.description,
            "disclaimer": self.disclaimer,
            "hotspots": [asdict(h) for h in self.hotspots],
        }


SCENE_3D_CATALOG: Dict[str, Scene3DSpec] = {
    "solar_system": Scene3DSpec(
        id="solar_system",
        title="Solar System Orbital Model",
        domain="Astronomy & Space",
        description="Interactive heliocentric model showing the Sun and planetary orbits with relative orbital motion.",
        disclaimer="Simplified educational model: orbital distances and planet sizes are compressed for clarity.",
        keywords=[
            "solar system", "planet", "planets", "sun", "orbit", "earth", "mars",
            "jupiter", "saturn", "mercury", "venus", "uranus", "neptune",
            "gravity", "heliocentric", "kepler", "saur mandal", "grah",
        ],
        hotspots=[
            Scene3DHotspot("sun", "Sun (Star)", "G-type main-sequence star containing 99.86% of the Solar System's mass; drives planetary orbits via gravity.", 1),
            Scene3DHotspot("inner", "Inner Rocky Planets", "Mercury, Venus, Earth, and Mars orbit closest to the Sun with shorter periods and rocky crusts.", 2),
            Scene3DHotspot("earth", "Earth & Habitability", "Orbits in the habitable zone (~1 AU) where liquid water and an atmosphere sustain life.", 3),
            Scene3DHotspot("outer", "Gas & Ice Giants", "Jupiter, Saturn, Uranus, and Neptune orbit farther out with thick atmospheres and ring/moon systems.", 4),
        ],
    ),
    "atom_molecule": Scene3DSpec(
        id="atom_molecule",
        title="Atomic & Molecular Structure (H₂O / Bohr Atom)",
        domain="Chemistry",
        description="Interactive 3D molecular geometry and electron orbital shell visualization.",
        disclaimer="Educational Bohr/ball-and-stick representation; real electron clouds are quantum probability orbitals.",
        keywords=[
            "atom", "atomic", "molecule", "molecular", "electron", "proton", "neutron",
            "nucleus", "covalent", "ionic", "bond", "h2o", "water molecule", "co2",
            "carbon", "oxygen", "hydrogen", "chemistry", "orbital", "valence", "anu", "paramanu",
        ],
        hotspots=[
            Scene3DHotspot("nucleus", "Nucleus (Protons + Neutrons)", "Dense positively charged center containing protons and neutrons.", 1),
            Scene3DHotspot("shells", "Valence Electron Shells", "Electrons occupy quantized energy levels; outer valence electrons govern chemical bonding.", 2),
            Scene3DHotspot("covalent", "Covalent Sharing (H₂O)", "Oxygen shares electron pairs with two Hydrogen atoms at ~104.5° bent geometry.", 3),
            Scene3DHotspot("polarity", "Molecular Polarity", "Unequal electron pull creates partial negative (δ-) and positive (δ+) poles.", 4),
        ],
    ),
    "cell_biology": Scene3DSpec(
        id="cell_biology",
        title="Eukaryotic Cell & Organelles",
        domain="Biology",
        description="Interactive 3D cross-section of a living cell highlighting key organelles and energy flow.",
        disclaimer="Simplified educational cell model showing major organelles for conceptual clarity.",
        keywords=[
            "cell", "biology", "organelle", "mitochondria", "nucleus", "dna",
            "chloroplast", "photosynthesis", "ribosome", "membrane", "cytoplasm",
            "eukaryotic", "plant cell", "animal cell", "koshika", "heart", "anatomy",
        ],
        hotspots=[
            Scene3DHotspot("membrane", "Plasma Membrane", "Selectively permeable lipid bilayer controlling what enters and exits the cell.", 1),
            Scene3DHotspot("nucleus", "Nucleus & DNA", "Stores genetic instructions (DNA) and coordinates gene expression.", 2),
            Scene3DHotspot("mitochondria", "Mitochondria (ATP)", "Converts glucose and oxygen into usable cellular energy (ATP) via respiration.", 3),
            Scene3DHotspot("chloroplast", "Chloroplast / Golgi", "Captures light energy in plant cells (photosynthesis) and packages proteins.", 4),
        ],
    ),
    "physics_wave": Scene3DSpec(
        id="physics_wave",
        title="Wave Propagation & Harmonic Motion",
        domain="Physics",
        description="Interactive 3D wave simulation demonstrating wavelength, amplitude, frequency, and energy transfer.",
        disclaimer="Idealized harmonic wave model without damping or medium dispersion.",
        keywords=[
            "wave", "waves", "frequency", "wavelength", "amplitude", "oscillation",
            "pendulum", "harmonic", "electromagnetic", "sound wave", "light wave",
            "force", "motion", "kinetic", "potential energy", "physics", "tarang",
        ],
        hotspots=[
            Scene3DHotspot("crest", "Crest & Trough", "Maximum positive and negative displacement from the equilibrium axis.", 1),
            Scene3DHotspot("amplitude", "Amplitude (A)", "Height of the wave from equilibrium; proportional to wave energy.", 2),
            Scene3DHotspot("wavelength", "Wavelength (λ)", "Spatial distance between two consecutive crests or identical phase points.", 3),
            Scene3DHotspot("propagation", "Phase & Energy Flow", "Particles oscillate locally while energy propagates forward at speed v = f · λ.", 4),
        ],
    ),
    "mechanical_gear": Scene3DSpec(
        id="mechanical_gear",
        title="Mechanical Gear Train & Torque Transmission",
        domain="Engineering",
        description="Interactive 3D meshed gear assembly illustrating gear ratios, angular velocity, and torque.",
        disclaimer="Simplified rigid-body gear train; friction and tooth backlash are omitted.",
        keywords=[
            "gear", "gears", "torque", "mechanical", "engine", "piston", "motor",
            "machine", "shaft", "rpm", "transmission", "robotics", "engineering",
            "lever", "pulley", "kinematics",
        ],
        hotspots=[
            Scene3DHotspot("driver", "Driver Gear (Input)", "Receives rotational power from the motor or prime mover.", 1),
            Scene3DHotspot("mesh", "Gear Mesh Contact", "Interlocking teeth transfer tangential force without slipping, reversing rotation direction.", 2),
            Scene3DHotspot("driven", "Driven Gear (Output)", "Larger tooth count reduces RPM while multiplying output torque proportionally.", 3),
            Scene3DHotspot("ratio", "Gear Ratio (N₂ / N₁)", "Speed and torque trade off inversely: τ_out / τ_in = ω_in / ω_out.", 4),
        ],
    ),
    "network_arch": Scene3DSpec(
        id="network_arch",
        title="3D Distributed System & Network Architecture",
        domain="Computer Science",
        description="Interactive 3D topology showing Client, Load Balancer, API Services, Cache, and Database packet flow.",
        disclaimer="Conceptual distributed architecture template; production topologies vary by scale and redundancy.",
        keywords=[
            "network", "architecture", "microservice", "microservices", "load balancer",
            "api gateway", "database", "cache", "redis", "distributed", "server",
            "client", "tcp", "http", "cloud", "system design", "backend", "kubernetes",
        ],
        hotspots=[
            Scene3DHotspot("client", "Client / Edge", "Initiates encrypted HTTPS/WebSocket requests toward the edge.", 1),
            Scene3DHotspot("balancer", "Load Balancer / Gateway", "Distributes traffic across healthy nodes, terminates TLS, and enforces rate limits.", 2),
            Scene3DHotspot("services", "Stateless API Nodes", "Execute business logic horizontally in parallel without local session lock-in.", 3),
            Scene3DHotspot("data", "Cache & Primary DB", "Low-latency in-memory cache absorbs hot reads; durable database persists transactions.", 4),
        ],
    ),
}


def match_3d_scene(prompt: str, topic: str = "") -> Optional[Scene3DSpec]:
    """Match a user prompt or active topic to a curated 3D educational scene."""
    combined = f"{prompt or ''} {topic or ''}".lower()
    best_scene = None
    best_score = 0
    for scene in SCENE_3D_CATALOG.values():
        score = sum(1 for kw in scene.keywords if kw in combined)
        if score > best_score:
            best_score = score
            best_scene = scene
    return best_scene if best_score >= 1 else None


def detect_diagram_type(prompt: str) -> Optional[str]:
    """Suggest the best Mermaid diagram type when a visual diagram adds clarity."""
    lower = (prompt or "").lower()
    if any(k in lower for k in ("flowchart", "flow chart", "workflow", "steps", "algorithm", "process", "lifecycle", "pipeline", "kaise kaam karta")):
        return "flowchart"
    if any(k in lower for k in ("sequence", "request", "response", "handshake", "oauth", "http", "api call")):
        return "sequence"
    if any(k in lower for k in ("mind map", "mindmap", "overview", "concepts", "branch")):
        return "mindmap"
    if any(k in lower for k in ("architecture", "system design", "block diagram", "components", "topology", "network")):
        return "flowchart"
    if any(k in lower for k in ("state", "transition", "finite state")):
        return "stateDiagram-v2"
    if any(k in lower for k in ("class diagram", "oop", "inheritance", "entity", "schema", "er diagram")):
        return "classDiagram"
    return None


def list_3d_scenes() -> List[dict]:
    """Return serializable metadata for all available 3D learning scenes."""
    return [scene.to_dict() for scene in SCENE_3D_CATALOG.values()]
