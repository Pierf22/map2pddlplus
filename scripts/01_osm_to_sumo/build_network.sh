#!/bin/bash
# Genera bologna.net.xml da SUMO plain-XML
# Richiede: netconvert installato (pacchetto sumo-tools)
netconvert \
  --node-files=bologna.nod.xml \
  --edge-files=bologna.edg.xml \
  --tllogic-files=bologna.tll.xml \
  --output-file=bologna.net.xml \
  --geometry.remove \
  --roundabouts.guess \
  --junctions.join \
  --tls.guess-signals \
  --lefthand false
echo "Rete SUMO generata: bologna.net.xml"
echo "Apri con: sumo-gui -n bologna.net.xml"
