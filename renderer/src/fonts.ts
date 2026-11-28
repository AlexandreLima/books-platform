// Carrega as Google Fonts (OFL) usadas pelos temas de pipeline/lem/themes/*.json.
// Tema novo com outra fonte? Adicione o import aqui; sem isso o navegador cai numa fonte padrão.
import { loadFont as fraunces } from "@remotion/google-fonts/Fraunces";
import { loadFont as inter } from "@remotion/google-fonts/Inter";
import { loadFont as nunitoSans } from "@remotion/google-fonts/NunitoSans";
import { loadFont as poppins } from "@remotion/google-fonts/Poppins";
import { loadFont as spaceGrotesk } from "@remotion/google-fonts/SpaceGrotesk";

inter("normal", { subsets: ["latin", "latin-ext"], weights: ["400", "700", "800"] });
nunitoSans("normal", { subsets: ["latin", "latin-ext"], weights: ["400", "700", "800"] });
fraunces("normal", { subsets: ["latin", "latin-ext"], weights: ["700", "800"] });
poppins("normal", { subsets: ["latin", "latin-ext"], weights: ["700", "800"] });
spaceGrotesk("normal", { subsets: ["latin", "latin-ext"], weights: ["700"] });
