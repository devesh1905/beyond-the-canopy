/* Beyond the Canopy: mock data for the coded mock screens.
   Everything here is illustrative. Species and places are real Nilgiris ones,
   but the observations, scores and counts are made up for the design.
   Loaded with a plain <script> tag so the pages also open from file://. */
window.MOCK = (function () {
  "use strict";

  var sites = [
    { id: "OOT-01", name: "Ooty, Doddabetta shola", lat: 11.40, lon: 76.73, elev: 2450 },
    { id: "AVL-02", name: "Avalanche", lat: 11.30, lon: 76.59, elev: 2040 },
    { id: "MDM-03", name: "Mudumalai", lat: 11.57, lon: 76.53, elev: 960 },
    { id: "SVE-04", name: "Silent Valley edge", lat: 11.13, lon: 76.46, elev: 1180 },
    { id: "NDV-05", name: "Naduvattam", lat: 11.48, lon: 76.55, elev: 1900 }
  ];

  // Sensitive species: coordinates shown rounded to 0.1 degrees.
  var sensitive = ["Nilgiritragus hylocrius", "Cuon alpinus", "Panthera tigris", "Panthera pardus"];

  function o(r) {
    var d = {
      timestamp: null, conformal_set: [], ood_score: 0, noise_score: 0.02,
      audio_label: null, audio_conf: null, image_label: null, image_conf: null,
      conflict: false, geo_prior: 0.8, plausibility: "plausible", unusual_score: 0.05,
      cluster_id: -1, neighbors: [], explanation: null, alts: []
    };
    for (var k in r) d[k] = r[k];
    if (d.modality === "audio" && d.audio_label == null && d.bucket !== "noise") { d.audio_label = d.pred_label; d.audio_conf = d.confidence; }
    if (d.modality === "image" && d.image_label == null && d.bucket !== "noise") { d.image_label = d.pred_label; d.image_conf = d.confidence; }
    d.sensitive = sensitive.indexOf(d.pred_label) >= 0;
    return d;
  }

  var observations = [
    o({ obs_id: "AUD:svv-0207", modality: "audio", timestamp: "2026-12-14T19:52", site_id: "SVE-04", bucket: "possibly_new",
        pred_common: null, pred_label: null, confidence: 0.21, ood_score: 2.41, noise_score: 0.06, cluster_id: 2, priority: 0.97,
        audio_label: "Raorchestes tinniens", audio_conf: 0.21, geo_prior: 0.44, plausibility: "rare_edge", unusual_score: 0.12,
        neighbors: ["AUD:svv-0198", "AUD:svv-0251", "AUD:oot-0611"], call: "clicks",
        alts: [["Raorchestes tinniens", 0.21], ["Raorchestes signatus", 0.17], ["Nyctibatrachus major", 0.09], ["Minervarya nilagirica", 0.06], ["Pseudophilautus wynaadensis", 0.05]],
        explanation: "No known species fits at 90%, so the set is empty. The call is a fast click train near 3.1 kHz after dusk. It sits closest to bush frogs (Raorchestes) but outside every template the model knows. The same sound appears at 2 sites on 5 nights. Worth a recording check by a frog specialist." }),
    o({ obs_id: "FUS:mdm-0067", modality: "fused", timestamp: "2026-12-11T05:48", site_id: "MDM-03", bucket: "uncertain",
        pred_common: "Dhole", pred_label: "Cuon alpinus", confidence: 0.64, conformal_set: ["Cuon alpinus", "Canis aureus"],
        ood_score: 0.9, audio_label: "Cuon alpinus", audio_conf: 0.81, image_label: "Canis aureus", image_conf: 0.78, conflict: true,
        geo_prior: 0.71, unusual_score: 0.18, priority: 0.93, neighbors: ["FUS:mdm-0059", "IMG:mdm-c02-0441", "AUD:mdm-0410"], call: "whistle",
        alts: [["Cuon alpinus", 0.64], ["Canis aureus", 0.29], ["Vulpes bengalensis", 0.03], ["Felis chaus", 0.02], ["Herpestes edwardsii", 0.01]],
        explanation: "Audio and image disagree. The whistle calls match dhole (81%), but the night frame looks more like a golden jackal (78%). Both live in Mudumalai. Check the frame first: dholes have a dark bushy tail, jackals a paler one." }),
    o({ obs_id: "AUD:avl-0144", modality: "audio", timestamp: "2026-12-09T06:14", site_id: "AVL-02", bucket: "possibly_new",
        pred_common: null, pred_label: null, confidence: 0.24, ood_score: 1.92, cluster_id: 1, priority: 0.89, geo_prior: 0.62,
        audio_label: "Sholicola major", audio_conf: 0.24, neighbors: ["AUD:avl-0160", "AUD:oot-0702", "AUD:avl-0088"], call: "whistle",
        alts: [["Sholicola major", 0.24], ["Sholicola albiventris", 0.19], ["Eumyias albicaudatus", 0.11], ["Anthus nilghiriensis", 0.08], ["Turdus simillimus", 0.05]],
        explanation: "No known species fits at 90%. A thin falling whistle, 4.2 to 2.8 kHz, at dawn. It is nearest to the sholakilis but shorter and lower than either. 14 similar calls form unknown cluster 1 across 3 sites above 2,000 m." }),
    o({ obs_id: "AUD:mdm-0455", modality: "audio", timestamp: "2026-12-16T07:02", site_id: "MDM-03", bucket: "known",
        pred_common: "Nilgiri laughingthrush", pred_label: "Montecincla cachinnans", confidence: 0.87, conformal_set: ["Montecincla cachinnans"],
        geo_prior: 0.06, plausibility: "implausible", unusual_score: 0.82, priority: 0.84, call: "chorus",
        neighbors: ["AUD:oot-0412", "AUD:oot-0530", "AUD:avl-0088"],
        alts: [["Montecincla cachinnans", 0.87], ["Pycnonotus jocosus", 0.05], ["Turdus simillimus", 0.03], ["Garrulax delesserti", 0.02], ["Myophonus horsfieldii", 0.01]],
        explanation: "The model is confident, but this laughingthrush lives in shola above about 1,200 m. Mudumalai at 960 m is well below its range. Either a rare downslope record or a mislabel. Listen for the rising laugh before accepting." }),
    o({ obs_id: "AUD:svv-0251", modality: "audio", timestamp: "2026-12-15T20:31", site_id: "SVE-04", bucket: "possibly_new",
        pred_common: null, pred_label: null, confidence: 0.19, ood_score: 2.12, cluster_id: 2, priority: 0.90, geo_prior: 0.44,
        audio_label: "Raorchestes tinniens", audio_conf: 0.19, call: "clicks", neighbors: ["AUD:svv-0207", "AUD:svv-0198", "AUD:oot-0611"],
        alts: [["Raorchestes tinniens", 0.19], ["Raorchestes signatus", 0.16], ["Nyctibatrachus major", 0.1], ["Minervarya nilagirica", 0.07], ["Ichthyophis beddomei", 0.02]],
        explanation: "Same click train as AUD:svv-0207, one night later. Part of unknown cluster 2." }),
    o({ obs_id: "AUD:avl-0160", modality: "audio", timestamp: "2026-12-12T06:09", site_id: "AVL-02", bucket: "possibly_new",
        pred_common: null, pred_label: null, confidence: 0.27, ood_score: 1.74, cluster_id: 1, priority: 0.82, call: "whistle",
        audio_label: "Sholicola major", audio_conf: 0.27, neighbors: ["AUD:avl-0144", "AUD:oot-0702", "AUD:avl-0088"],
        alts: [["Sholicola major", 0.27], ["Sholicola albiventris", 0.2], ["Eumyias albicaudatus", 0.09], ["Anthus nilghiriensis", 0.07], ["Ficedula nigrorufa", 0.04]],
        explanation: "Another member of unknown cluster 1, the falling dawn whistle." }),
    o({ obs_id: "IMG:oot-c03-0076", modality: "image", timestamp: "2026-12-05T16:40", site_id: "OOT-01", bucket: "known",
        pred_common: "Indian peafowl", pred_label: "Pavo cristatus", confidence: 0.9, conformal_set: ["Pavo cristatus"],
        geo_prior: 0.18, plausibility: "rare_edge", unusual_score: 0.71, priority: 0.74, neighbors: ["FUS:mdm-0023", "IMG:mdm-c04-0917", "IMG:mdm-c02-0441"],
        alts: [["Pavo cristatus", 0.9], ["Gallus sonneratii", 0.06], ["Galloperdix spadicea", 0.02], ["Francolinus pondicerianus", 0.01], ["Columba elphinstonii", 0.01]],
        explanation: "Peafowl are common in the foothills but rare at 2,450 m. The bird is clear in the frame, so this is likely a real upslope record. Peafowl have been moving upslope in the Nilgiris, so it is worth logging." }),
    o({ obs_id: "AUD:ndv-0044", modality: "audio", timestamp: "2026-12-03T23:10", site_id: "NDV-05", bucket: "possibly_new",
        pred_common: null, pred_label: null, confidence: 0.12, ood_score: 1.55, noise_score: 0.46, cluster_id: 3, priority: 0.71, call: "hum",
        neighbors: ["AUD:mdm-0302", "AUD:oot-0530", "AUD:avl-0191"],
        alts: [["Gryllidae sp.", 0.12], ["Nyctibatrachus major", 0.06], ["Otus bakkamoena", 0.04], ["Ketupa zeylonensis", 0.03], ["Rhacophorus malabaricus", 0.02]],
        explanation: "Steady 50 Hz harmonics at one station only, every night. Cluster 3 is flagged as a likely recorder artefact, not an animal." }),
    o({ obs_id: "IMG:ndv-c01-0215", modality: "image", timestamp: "2026-12-08T02:17", site_id: "NDV-05", bucket: "uncertain",
        pred_common: "Leopard", pred_label: "Panthera pardus", confidence: 0.61, conformal_set: ["Panthera pardus", "Felis chaus", "Prionailurus rubiginosus"],
        ood_score: 0.7, priority: 0.66, neighbors: ["IMG:mdm-c02-0450", "IMG:mdm-c04-0917", "IMG:avl-c07-1182"],
        alts: [["Panthera pardus", 0.61], ["Felis chaus", 0.22], ["Prionailurus rubiginosus", 0.09], ["Paradoxurus hermaphroditus", 0.05], ["Viverricula indica", 0.02]],
        explanation: "Only the hindquarters are in frame and the IR flash washed out the coat. The size points to a leopard, but a jungle cat cannot be ruled out. Check the next frames in the burst." }),
    o({ obs_id: "IMG:svv-c01-0332", modality: "image", timestamp: "2026-12-13T09:21", site_id: "SVE-04", bucket: "uncertain",
        pred_common: "Nilgiri langur", pred_label: "Semnopithecus johnii", confidence: 0.63, conformal_set: ["Semnopithecus johnii", "Macaca radiata"],
        priority: 0.62, neighbors: ["IMG:mdm-c04-0930", "IMG:svv-c01-0340", "IMG:mdm-c05-1290"],
        alts: [["Semnopithecus johnii", 0.63], ["Macaca radiata", 0.28], ["Macaca silenus", 0.05], ["Ratufa indica", 0.03], ["Funambulus tristriatus", 0.01]] }),
    o({ obs_id: "AUD:svv-0131", modality: "audio", timestamp: "2026-12-10T05:58", site_id: "SVE-04", bucket: "uncertain",
        pred_common: "Malabar whistling thrush", pred_label: "Myophonus horsfieldii", confidence: 0.58,
        conformal_set: ["Myophonus horsfieldii", "Turdus simillimus"], ood_score: 0.8, priority: 0.61, call: "whistle",
        neighbors: ["AUD:oot-0611", "AUD:avl-0088", "AUD:svv-0098"],
        alts: [["Myophonus horsfieldii", 0.58], ["Turdus simillimus", 0.31], ["Copsychus saularis", 0.05], ["Eumyias albicaudatus", 0.03], ["Montecincla cachinnans", 0.01]],
        explanation: "The whistling school-boy song is likely, but a stream masks the second half. The Indian blackbird stays in the 90% set." }),
    o({ obs_id: "AUD:mdm-0477", modality: "audio", timestamp: "2026-12-17T12:40", site_id: "MDM-03", bucket: "possibly_new",
        pred_common: null, pred_label: null, confidence: 0.15, ood_score: 1.61, noise_score: 0.31, cluster_id: 4, priority: 0.58, call: "buzz",
        neighbors: ["AUD:mdm-0302", "AUD:mdm-0410", "AUD:svv-0098"],
        alts: [["Cicadidae sp.", 0.15], ["Gryllidae sp.", 0.11], ["Pycnonotus jocosus", 0.04], ["Dicrurus macrocercus", 0.02], ["Acridotheres tristis", 0.02]],
        explanation: "Broadband buzz from 6 to 9 kHz at midday. Cluster 4 is probably a cicada chorus, which the bird and frog model does not cover." }),
    o({ obs_id: "AUD:avl-0233", modality: "audio", timestamp: "2026-12-07T06:33", site_id: "AVL-02", bucket: "uncertain",
        pred_common: "Black-and-orange flycatcher", pred_label: "Ficedula nigrorufa", confidence: 0.52,
        conformal_set: ["Ficedula nigrorufa", "Eumyias albicaudatus", "Culicicapa ceylonensis"], ood_score: 1.1, priority: 0.57, call: "chorus",
        neighbors: ["AUD:avl-0088", "AUD:avl-0144", "AUD:oot-0702"],
        alts: [["Ficedula nigrorufa", 0.52], ["Eumyias albicaudatus", 0.24], ["Culicicapa ceylonensis", 0.13], ["Sholicola major", 0.05], ["Phylloscopus occipitalis", 0.03]] }),
    o({ obs_id: "AUD:oot-0412", modality: "audio", timestamp: "2026-12-14T06:21", site_id: "OOT-01", bucket: "known",
        pred_common: "Nilgiri laughingthrush", pred_label: "Montecincla cachinnans", confidence: 0.94, conformal_set: ["Montecincla cachinnans"],
        ood_score: -0.6, geo_prior: 0.91, priority: 0.22, call: "chorus", neighbors: ["AUD:oot-0530", "AUD:avl-0088", "AUD:oot-0611"],
        alts: [["Montecincla cachinnans", 0.94], ["Pycnonotus jocosus", 0.02], ["Turdus simillimus", 0.01], ["Garrulax delesserti", 0.01], ["Myophonus horsfieldii", 0.01]],
        explanation: "A clear rising laugh, typical of this shola endemic. Expected here and this month." }),
    o({ obs_id: "AUD:avl-0088", modality: "audio", timestamp: "2026-12-06T06:47", site_id: "AVL-02", bucket: "known",
        pred_common: "Nilgiri flycatcher", pred_label: "Eumyias albicaudatus", confidence: 0.88, conformal_set: ["Eumyias albicaudatus"],
        ood_score: -0.3, geo_prior: 0.88, priority: 0.24, call: "whistle", neighbors: ["AUD:avl-0233", "AUD:oot-0702", "AUD:avl-0144"],
        alts: [["Eumyias albicaudatus", 0.88], ["Ficedula nigrorufa", 0.05], ["Culicicapa ceylonensis", 0.03], ["Sholicola major", 0.02], ["Cyornis tickelliae", 0.01]] }),
    o({ obs_id: "FUS:mdm-0023", modality: "fused", timestamp: "2026-12-02T06:05", site_id: "MDM-03", bucket: "known",
        pred_common: "Indian peafowl", pred_label: "Pavo cristatus", confidence: 0.97, conformal_set: ["Pavo cristatus"],
        audio_label: "Pavo cristatus", audio_conf: 0.95, image_label: "Pavo cristatus", image_conf: 0.91, geo_prior: 0.95, priority: 0.12, call: "chorus",
        neighbors: ["IMG:oot-c03-0076", "AUD:mdm-0410", "IMG:mdm-c04-0917"],
        alts: [["Pavo cristatus", 0.97], ["Gallus sonneratii", 0.02], ["Galloperdix spadicea", 0.01], ["Francolinus pondicerianus", 0], ["Columba elphinstonii", 0]] }),
    o({ obs_id: "IMG:avl-c07-1182", modality: "image", timestamp: "2026-12-04T08:12", site_id: "AVL-02", bucket: "known",
        pred_common: "Nilgiri tahr", pred_label: "Nilgiritragus hylocrius", confidence: 0.92, conformal_set: ["Nilgiritragus hylocrius"],
        geo_prior: 0.83, priority: 0.31, neighbors: ["IMG:mdm-c04-0917", "IMG:mdm-c02-0441", "IMG:svv-c01-0332"],
        alts: [["Nilgiritragus hylocrius", 0.92], ["Rusa unicolor", 0.04], ["Muntiacus vaginalis", 0.02], ["Bos gaurus", 0.01], ["Axis axis", 0.01]],
        explanation: "A saddleback male on open grassland. Endangered, so the location is rounded to 0.1 degrees." }),
    o({ obs_id: "IMG:mdm-c02-0441", modality: "image", timestamp: "2026-12-01T18:33", site_id: "MDM-03", bucket: "known",
        pred_common: "Gaur", pred_label: "Bos gaurus", confidence: 0.96, conformal_set: ["Bos gaurus"], geo_prior: 0.94, priority: 0.1,
        alts: [["Bos gaurus", 0.96], ["Bubalus arnee", 0.02], ["Rusa unicolor", 0.01], ["Elephas maximus", 0.01], ["Sus scrofa", 0]] }),
    o({ obs_id: "IMG:mdm-c04-0917", modality: "image", timestamp: "2026-12-10T21:04", site_id: "MDM-03", bucket: "known",
        pred_common: "Sambar", pred_label: "Rusa unicolor", confidence: 0.89, conformal_set: ["Rusa unicolor"], geo_prior: 0.92, priority: 0.14,
        alts: [["Rusa unicolor", 0.89], ["Axis axis", 0.06], ["Muntiacus vaginalis", 0.03], ["Bos gaurus", 0.01], ["Sus scrofa", 0.01]] }),
    o({ obs_id: "IMG:mdm-c02-0450", modality: "image", timestamp: "2026-12-12T03:42", site_id: "MDM-03", bucket: "known",
        pred_common: "Tiger", pred_label: "Panthera tigris", confidence: 0.93, conformal_set: ["Panthera tigris"], geo_prior: 0.86, priority: 0.35,
        alts: [["Panthera tigris", 0.93], ["Panthera pardus", 0.05], ["Felis chaus", 0.01], ["Cuon alpinus", 0.01], ["Bos gaurus", 0]] }),
    o({ obs_id: "IMG:mdm-c05-1290", modality: "image", timestamp: "2026-12-09T17:55", site_id: "MDM-03", bucket: "known",
        pred_common: "Asian elephant", pred_label: "Elephas maximus", confidence: 0.98, conformal_set: ["Elephas maximus"], geo_prior: 0.96, priority: 0.08,
        alts: [["Elephas maximus", 0.98], ["Bos gaurus", 0.01], ["Bubalus arnee", 0.01], ["Rusa unicolor", 0], ["Sus scrofa", 0]] }),
    o({ obs_id: "IMG:mdm-c04-0930", modality: "image", timestamp: "2026-12-11T10:26", site_id: "MDM-03", bucket: "known",
        pred_common: "Malabar giant squirrel", pred_label: "Ratufa indica", confidence: 0.9, conformal_set: ["Ratufa indica"], geo_prior: 0.89, priority: 0.13,
        alts: [["Ratufa indica", 0.9], ["Funambulus tristriatus", 0.06], ["Petaurista philippensis", 0.02], ["Semnopithecus johnii", 0.01], ["Macaca radiata", 0.01]] }),
    o({ obs_id: "AUD:oot-0611", modality: "audio", timestamp: "2026-12-15T05:51", site_id: "OOT-01", bucket: "known",
        pred_common: "Indian blackbird", pred_label: "Turdus simillimus", confidence: 0.86, conformal_set: ["Turdus simillimus"], geo_prior: 0.87, priority: 0.2, call: "whistle",
        alts: [["Turdus simillimus", 0.86], ["Myophonus horsfieldii", 0.08], ["Copsychus saularis", 0.03], ["Montecincla cachinnans", 0.02], ["Eumyias albicaudatus", 0.01]] }),
    o({ obs_id: "AUD:svv-0098", modality: "audio", timestamp: "2026-12-08T07:15", site_id: "SVE-04", bucket: "known",
        pred_common: "Malabar grey hornbill", pred_label: "Ocyceros griseus", confidence: 0.91, conformal_set: ["Ocyceros griseus"], geo_prior: 0.9, priority: 0.16, call: "chorus",
        alts: [["Ocyceros griseus", 0.91], ["Buceros bicornis", 0.04], ["Psittacula columboides", 0.02], ["Dendrocitta leucogastra", 0.02], ["Pycnonotus jocosus", 0.01]] }),
    o({ obs_id: "AUD:oot-0702", modality: "audio", timestamp: "2026-12-16T07:30", site_id: "OOT-01", bucket: "known",
        pred_common: "Nilgiri pipit", pred_label: "Anthus nilghiriensis", confidence: 0.83, conformal_set: ["Anthus nilghiriensis"], geo_prior: 0.84, priority: 0.27, call: "whistle",
        alts: [["Anthus nilghiriensis", 0.83], ["Anthus rufulus", 0.1], ["Mirafra affinis", 0.03], ["Sholicola major", 0.02], ["Eumyias albicaudatus", 0.01]] }),
    o({ obs_id: "AUD:oot-0655", modality: "audio", timestamp: "2026-12-17T08:02", site_id: "OOT-01", bucket: "known",
        pred_common: "Nilgiri wood pigeon", pred_label: "Columba elphinstonii", confidence: 0.81, conformal_set: ["Columba elphinstonii"], geo_prior: 0.8, priority: 0.29, call: "hum",
        alts: [["Columba elphinstonii", 0.81], ["Streptopelia chinensis", 0.11], ["Ducula badia", 0.04], ["Treron affinis", 0.02], ["Chalcophaps indica", 0.01]] }),
    o({ obs_id: "AUD:mdm-0410", modality: "audio", timestamp: "2026-12-13T06:40", site_id: "MDM-03", bucket: "known",
        pred_common: "Red-whiskered bulbul", pred_label: "Pycnonotus jocosus", confidence: 0.95, conformal_set: ["Pycnonotus jocosus"], geo_prior: 0.93, priority: 0.09, call: "chorus",
        alts: [["Pycnonotus jocosus", 0.95], ["Pycnonotus cafer", 0.03], ["Hypsipetes ganeesa", 0.01], ["Montecincla cachinnans", 0.01], ["Dicrurus paradiseus", 0]] }),
    o({ obs_id: "AUD:oot-0530", modality: "audio", timestamp: "2026-12-14T15:12", site_id: "OOT-01", bucket: "noise",
        pred_common: null, pred_label: null, confidence: 0.08, noise_score: 0.97, ood_score: 3.1, priority: 0.03, call: "rain", noise_kind: "Rain on the recorder housing" }),
    o({ obs_id: "AUD:avl-0191", modality: "audio", timestamp: "2026-12-07T11:26", site_id: "AVL-02", bucket: "noise",
        pred_common: null, pred_label: null, confidence: 0.05, noise_score: 0.93, ood_score: 2.8, priority: 0.02, call: "saw", noise_kind: "Vehicle engine on the Avalanche road" }),
    o({ obs_id: "AUD:mdm-0302", modality: "audio", timestamp: "2026-12-05T14:03", site_id: "MDM-03", bucket: "noise",
        pred_common: null, pred_label: null, confidence: 0.06, noise_score: 0.88, ood_score: 2.5, priority: 0.02, call: "rain", noise_kind: "Wind gusting across the microphone" }),
    o({ obs_id: "AUD:svv-0277", modality: "audio", timestamp: "2026-12-18T10:47", site_id: "SVE-04", bucket: "noise",
        pred_common: null, pred_label: null, confidence: 0.04, noise_score: 0.95, ood_score: 3.3, priority: 0.02, call: "saw", noise_kind: "Chainsaw, about 300 m away" }),
    o({ obs_id: "IMG:avl-c07-1190", modality: "image", timestamp: "2026-12-04T13:30", site_id: "AVL-02", bucket: "noise",
        pred_common: null, pred_label: null, confidence: 0.03, noise_score: 0.91, priority: 0.01, noise_kind: "Blank frame, grass moving in wind" })
  ];

  var clusters = [
    { cluster_id: 1, n: 14, medoid_obs_id: "AUD:avl-0144", dbcv: 0.71, n_sites: 3, n_days: 9, artefact_flag: false,
      top_guess: "Sholicola (sholakili)", umap_x: 0.68, umap_y: 0.74,
      summary: "Thin falling whistle at dawn, 4.2 to 2.8 kHz, on shola edges above 2,000 m." },
    { cluster_id: 2, n: 23, medoid_obs_id: "AUD:svv-0207", dbcv: 0.82, n_sites: 2, n_days: 5, artefact_flag: false,
      top_guess: "Raorchestes (bush frog)", umap_x: 0.2, umap_y: 0.7,
      summary: "Fast click train near 3.1 kHz after dusk, along streams at the Silent Valley edge." },
    { cluster_id: 3, n: 9, medoid_obs_id: "AUD:ndv-0044", dbcv: 0.44, n_sites: 1, n_days: 11, artefact_flag: true,
      top_guess: "Recorder hum", umap_x: 0.82, umap_y: 0.2,
      summary: "Steady 50 Hz harmonics at one station only. Likely equipment, not an animal." },
    { cluster_id: 4, n: 6, medoid_obs_id: "AUD:mdm-0477", dbcv: 0.58, n_sites: 2, n_days: 3, artefact_flag: false,
      top_guess: "Cicada chorus (Insecta)", umap_x: 0.42, umap_y: 0.18,
      summary: "Broadband buzz from 6 to 9 kHz at midday in Mudumalai dry forest." }
  ];

  // Evaluation numbers in the shape of outputs/metrics.json.
  var metrics = {
    known_top1: 0.89, known_top5: 0.986, open_set_auroc: 0.946, noise_auroc: 0.9998,
    conformal_coverage: 0.89, conformal_target: 0.9, dbcv: 0.78, fused: 0.93,
    audio_only: 0.89, image_only: 0.52, n_known_species: 22
  };

  // Stress test: the same clip with damage added.
  var stress = [
    { case: "Clean", call: "whistle", bucket: "known", conf: 0.91, expect: "Known" },
    { case: "Rain at 0 dB", call: "rain", bucket: "known", conf: 0.78, expect: "Known or uncertain" },
    { case: "Chainsaw at -5 dB", call: "saw", bucket: "uncertain", conf: 0.55, expect: "Uncertain" },
    { case: "Engine idling", call: "hum", bucket: "known", conf: 0.83, expect: "Known or uncertain" },
    { case: "Dawn chorus overlap", call: "chorus", bucket: "uncertain", conf: 0.57, expect: "Uncertain, several species in the set" },
    { case: "Noise only", call: "rain", bucket: "noise", conf: 0.04, expect: "Noise" }
  ];

  // Base model vs Canopy Analyst explanation scores (0 to 1).
  // Base model numbers match the first evaluation run; the Analyst row is a target, not a result yet.
  var analyst = {
    keys: ["Faithful", "Format", "Decision", "Plain words", "Priority"],
    base: { name: "Base model", values: [1.0, 1.0, 0.84, 0.28, 0.5], n: 160 },
    tuned: { name: "Canopy Analyst (target)", values: [1.0, 1.0, 0.92, 0.85, 0.8], n: 160 },
    example: {
      obs_id: "FUS:mdm-0067",
      base: "The observation FUS:mdm-0067 has an audio prediction of Cuon alpinus with confidence 0.81 and an image prediction of Canis aureus with confidence 0.78, indicating a modality conflict. The calibrated confidence is 0.64 and the conformal set contains 2 labels. Priority 0.93.",
      tuned: "Audio and image disagree. The whistles sound like dhole, but the frame looks more like a golden jackal. Both live in Mudumalai. Check the frame first: dholes have a dark bushy tail. Review this one first."
    }
  };

  var groups = ["Birds", "Mammals", "Amphibians"];

  return {
    note: "Mock data, illustrative only",
    sites: sites, observations: observations, clusters: clusters, metrics: metrics,
    stress: stress, analyst: analyst, groups: groups,
    totals: { observations: 4812, species: 61, conflicts: 37, clusters: 4,
              buckets: { known: 3104, uncertain: 702, possibly_new: 418, noise: 588 } }
  };
})();
