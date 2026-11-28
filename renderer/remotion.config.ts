import { Config } from "@remotion/cli/config";

Config.setVideoImageFormat("jpeg");
Config.setCodec("h264");
Config.setOverwriteOutput(true);
// A pasta public/ recebe, a cada render, uma cópia dos áudios/imagens do projeto (feita pelo pipeline).
