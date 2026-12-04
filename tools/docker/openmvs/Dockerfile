# Chantrea 3D Factory — OpenMVS 2.4.0 sur CPU, isolé dans un conteneur.
#
# Binaires officiels (OpenMVS_Ubuntu_x64.zip, AGPL-3.0), non modifiés, appelés en ligne de commande.
# Ils ne dépendent que de la libc, de libstdc++ et de libgomp.
#
# Contexte de construction : le dossier qui contient bin/ (binaires extraits du zip officiel).
#   docker build -t chantrea-openmvs:2.4.0 -f tools/docker/openmvs/Dockerfile <dossier contenant bin/>
#
# Empreinte attendue du zip : sha256 7104ae1ddd6ca38fbca9e0e4a70b20af59e21e0b497eb7181c864fbf38ca8d00
FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends libgomp1 \
 && rm -rf /var/lib/apt/lists/*

# Sans Viewer (interface graphique) ni Tests.
COPY \
     bin/InterfaceCOLMAP bin/DensifyPointCloud bin/ReconstructMesh \
     bin/RefineMesh bin/TextureMesh bin/TransformScene \
     /opt/openmvs/bin/

ENV PATH=/opt/openmvs/bin:$PATH
WORKDIR /work
