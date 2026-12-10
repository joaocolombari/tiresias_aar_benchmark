# Title and Abstract Screening

## Decision in one paragraph

The review combines two database queries run in Web of Science and Scopus. Query 1 covers work that uses the AAR or augmented-hearing vocabulary. Query 2 covers listener-steered hearing devices (head orientation, gaze or decoded attention driving gain, beamforming or extraction) that usually never use the term "augmented reality". After deduplication within and across queries, 412 unique records were screened. 33 were retained as core evidence and 21 as supporting evidence; the other 358 were excluded. The 24 priority-A records below are the reading set; all of them were read in full in `FULL_TEXT_REVIEW.md`. Priority B is for gaps and interpretation, and priority C is reference-only.

This is intentionally strict. A paper was not retained merely because it describes a technology used somewhere in the pipeline. Generic binaural rendering, room-response generation, hear-through equalization, audio coding, or EEG decoders that never drive any audio processing do not enter the review unless they help answer the question below.

## Review question

Which work directly supports an AAR system that represents or extracts controllable auditory sources, changes their gains according to listener intent or spatial context (head orientation, gaze or decoded attention), and preserves a plausible binaural scene under practical constraints such as control error, decision delay, separation leakage and latency?

## Search strings

Both queries were run as `TS=(...)` in Web of Science Core Collection and as `TITLE-ABS-KEY(...)` in Scopus with the same expression.

**Query 1, AAR and augmented hearing** (run 2026-11-30; recorded in `search_manifest.json`; exports `wos/query.bib`, `scopus/query.bib`):

```text
TS=(
  "augmented auditory reality"
  OR "auditory augmented reality"
  OR "audio augmented reality"
  OR "augmented reality audio"
  OR "augmented hearing"
  OR ("augmented reality" AND ("hearing aid*" OR hearable* OR earable*))
)
```

**Query 2, listener-steered hearing devices** (run 2026-12-07; recorded in `search_manifest.json`; exports `wos/query-complementary.bib`, `scopus/query-complementary.bib`; record-level decisions in `complementary_screening.json`):

```text
TS=(
  (("hearing aid*" OR hearable* OR earable* OR "augmented hearing" OR "smart glasses" OR "listening device*")
   AND ("head orientation" OR "head movement*" OR "head tracking" OR gaze OR "attention decoding" OR "visually guided")
   AND (steer* OR "gain control" OR beamform* OR remix* OR "source separation" OR "speech enhancement" OR "speech extraction"))
  OR
  (("source remixing" OR "binaural remixing" OR "per-source gain" OR "source-specific gain" OR "soundscape control" OR "auditory scene control")
   AND (latency OR delay OR leakage OR crosstalk OR distortion OR artifact*))
)
```

## Search accounting

| Stage | Query 1 | Query 2 | Total |
|---|---:|---:|---:|
| Web of Science export | 207 | 54 | 261 |
| Scopus export | 332 | 73 | 405 |
| Raw records | 539 | 127 | 666 |
| Duplicates within the query (between databases) | 197 | 52 | 249 |
| Records already retrieved by Query 1 | - | 5 (3 studies) | 5 |
| Unique records screened | 342 | 70 | 412 |
| Core evidence | 19 | 14 | 33 |
| Supporting evidence | 8 | 13 | 21 |
| Excluded | 315 | 43 | 358 |

Deduplication used exact normalized DOI, then normalized title. The 3 studies returned by both queries (Corey and Singer 2020, the SPEAR challenge, and Brain-Controlled Augmented Hearing) keep their Query 1 decisions. Query 1 records have numeric IDs (`001`-`342`); Query 2 records have `C` IDs (`C001`-`C070`). Abstracts were available for 337 of 342 Query 1 records and for all 70 Query 2 records; the five without abstracts were excluded by title because none described source-object remixing or separator requirements.

## Eligibility criteria

### Include as core evidence

- Defines the relevant real-scene-plus-controllable-object interpretation of AAR.
- Separates, extracts, or remixes individual sources for augmented hearing.
- Connects listener intent or spatial context to source-specific processing.
- Evaluates binaural separation with spatial-cue preservation, moving sources, leakage, causality, or latency.
- Steers source-specific gain, beamforming, or extraction from head orientation, gaze, or decoded attention, and evaluates the resulting audio.
- Quantifies how control errors, decision delay, or control accuracy propagate to enhancement or intelligibility.

### Include as supporting evidence

- Directly informs separator latency, listener-intent modeling, real/virtual mixing, perceptual interpretation, or a relevant egocentric benchmark dataset.
- Measures head or gaze behaviour that bounds plausible orientation errors (undershoot, switching).
- Earlier or companion versions of a core system, or robustness of steering to head movement.

### Exclude

- AAR used only for navigation, museums, games, sonification, art, or accessibility cues.
- Rendering, room acoustics, HRTF/BRIR generation, localization, or transparency without source-object control.
- Generic hearing-aid enhancement or source separation with no link to AAR remixing, intent, or scene control.
- Clinical, safety, or assistive applications unrelated to the proposed processing path.
- Conference containers, corrections, and clearly superseded versions.
- EEG attention-decoding methods that report only decoding accuracy, with no gain or enhancement stage.
- Gaze or eye-movement sensors, or localization with head-motion compensation, evaluated without source-specific audio processing.

## Priority A: read now

| ID | Year | Study | Role in the paper | DOI |
|---:|---:|---|---|---|
| C001 | 2027 | Gaze-Guided Auditory Focus: A Framework for Eye-Pose-Driven Noise-Resistant Speech Enhancement | Separates voices from an array and uses eye gaze plus head pose to select which separated voice to prioritize. | [10.1007/978-981-92-3586-5_9](https://doi.org/10.1007/978-981-92-3586-5_9) |
| 084 | 2026 | AUDITORY-INSPIRED TRANSFORMER FOR BINAURAL SPEECH ENHANCEMENT AND SPATIAL CUE PRESERVATION | Binaural enhancement architecture evaluated for speech quality, intelligibility, and spatial-cue preservation. | [10.1109/icassp55912.2026.11462218](https://doi.org/10.1109/icassp55912.2026.11462218) |
| 168 | 2026 | Fine-grained Soundscape Control for Augmented Hearing | Real-time multi-output extraction with independent per-class control on hearables. | [10.1145/3745756.3809210](https://doi.org/10.1145/3745756.3809210) |
| C007 | 2026 | Impact of auditory attention decoding accuracy on noise reduction systems for hearing aids | Maps AAD accuracy and decision-window length to PESQ/STOI of a multichannel Wiener filter; derives quantitative requirements for the control signal. | [10.1016/j.bspc.2025.109162](https://doi.org/10.1016/j.bspc.2025.109162) |
| C016 | 2025 | Real-time control of a hearing instrument with EEG-based attention decoding | Real-time hearing-instrument platform in which decoded attention steers gains of beamformer-separated speech streams. | [10.1088/1741-2552/ad867c](https://doi.org/10.1088/1741-2552/ad867c) |
| 113 | 2024 | Brain-Controlled Augmented Hearing for Spatially Moving Conversations in Multi-Talker Environments | End-to-end attended-source control combining listener intent with binaural source separation. | [10.1002/advs.202401379](https://doi.org/10.1002/advs.202401379) |
| 117 | 2024 | CATSE: A Context-Aware Framework for Causal Target Sound Extraction | Causal low-latency target extraction explicitly motivated by augmented hearing. | [10.23919/eusipco63174.2024.10715036](https://doi.org/10.23919/eusipco63174.2024.10715036) |
| 170 | 2024 | FoVNet: Configurable Field-of-View Speech Enhancement with Low Computation and Distortion for Smart Glasses | Configurable spatial-region enhancement designed for low-compute augmented-hearing devices. | [10.21437/interspeech.2024-2124](https://doi.org/10.21437/interspeech.2024-2124) |
| 220 | 2024 | Look Once to Hear: Target Speech Hearing with Noisy Examples | Real-time hearable target-speech extraction controlled by a natural listener-facing enrollment cue. | [10.1145/3613904.3642057](https://doi.org/10.1145/3613904.3642057) |
| 311 | 2024 | Taxonomy and definition of audio augmented reality (AAR): A grounded theory study | Recent grounded definition and taxonomy needed to delimit AAR precisely. | [10.1016/j.ijhcs.2023.103179](https://doi.org/10.1016/j.ijhcs.2023.103179) |
| C026 | 2024 | PROBABILISTIC GAIN CONTROL IN A MULTI-SPEAKER SETTING USING EEG-BASED AUDITORY ATTENTION DECODING | Converts noisy attention decisions into a per-speaker gain control system for an arbitrary number of competing talkers. | [10.23919/eusipco63174.2024.10715360](https://doi.org/10.23919/eusipco63174.2024.10715360) |
| C030 | 2023 | Practical utility of a head-mounted gaze-directed beamforming system | Gaze-yoked simulated beamformer evaluated against natural binaural hearing in an ongoing multi-talker task. | [10.1121/10.0023961](https://doi.org/10.1121/10.0023961) |
| 094 | 2022 | Augmented/Mixed Reality Audio for Hearables: Sensing, control, and rendering | Direct review of sensing, control, and rendering for hearables and augmented/mixed-reality audio. | [10.1109/msp.2021.3110108](https://doi.org/10.1109/msp.2021.3110108) |
| 211 | 2022 | Learning to Separate Voices by Spatial Regions | Separates binaural mixtures by spatial region for selective hearing and audio AAR. | - |
| C032 | 2022 | Sound Source Selection Based on Head Movements in Natural Group Conversation | Head angle as a talker-selection signal in natural group conversation; quantifies undershoot and layout dependence. | [10.1177/23312165221097789](https://doi.org/10.1177/23312165221097789) |
| 109 | 2021 | Binaural speech separation of moving speakers with preserved spatial cues | Binaural separation of moving speakers with explicit spatial-cue preservation. | [10.21437/interspeech.2021-1372](https://doi.org/10.21437/interspeech.2021-1372) |
| 105 | 2020 | Binaural Audio Source Remixing with Microphone Array Listening Devices | Directly formulates independent source-level remixing while preserving binaural cues. | [10.1109/icassp40776.2020.9053225](https://doi.org/10.1109/icassp40776.2020.9053225) |
| 201 | 2020 | Interactive auditory mediated reality: Towards user-defined personal soundscapes | Defines user-controlled nonuniform manipulation of real-world sound sources. | [10.1145/3357236.3395493](https://doi.org/10.1145/3357236.3395493) |
| 262 | 2020 | Potential of Augmented Reality Platforms to Improve Individual Hearing Aids and to Support More Ecologically Valid Research | Central conceptual basis for digital auditory objects generated by separation and controlled by attention. | [10.1097/aud.0000000000000961](https://doi.org/10.1097/aud.0000000000000961) |
| 278 | 2020 | Real-Time Binaural Speech Separation with Preserved Spatial Cues | Real-time binaural source separation that preserves interaural cues and enables scene modification. | [10.1109/icassp40776.2020.9053215](https://doi.org/10.1109/icassp40776.2020.9053215) |
| C041 | 2020 | An Interpretable Performance Metric for Auditory Attention Decoding Algorithms in a Context of Neuro-Steered Gain Control | Markov-chain model of attention-steered gain control (MESD) that turns decision delay and accuracy into switch time. | [10.1109/tnsre.2019.2952724](https://doi.org/10.1109/tnsre.2019.2952724) |
| C043 | 2020 | Cognitive-Driven Binaural Beamforming Using EEG-Based Auditory Attention Decoding | Binaural LCMV beamformer steered by attention decoding, preserving the spatial impression and controlling interferer suppression. | [10.1109/taslp.2020.2969779](https://doi.org/10.1109/taslp.2020.2969779) |
| C053 | 2019 | On the Interaction of Head and Gaze Control With Acoustic Beam Width of a Simulated Beamformer in a Two-Talker Scenario | Head- versus gaze-steered beamformers of two widths with static and switching targets; isolates steering error effects on intelligibility. | [10.1177/2331216519876795](https://doi.org/10.1177/2331216519876795) |
| C040 | 2018 | A gaze-based attention model for spatially-aware hearing AIDS (indexed as 2020) | Attention model combining gaze and head tracking with estimated source positions to select acoustic source objects. | - |

## Priority B: read if needed

These records fill conceptual, perceptual, latency, behavioural or historical gaps. They should not delay the manuscript outline.

| ID | Year | Study | Why retained | DOI |
|---:|---:|---|---|---|
| C008 | 2026 | Motion-Steered Noise Management in Hearing Aids Reduces Listening Effort and Stress Indexed by Pupil Size and Heart Rate | Motion-steered noise management evaluated with free head and body movement in VR. | [10.1097/aud.0000000000001825](https://doi.org/10.1097/aud.0000000000001825) |
| 161 | 2024 | Exploring the Alteration and Masking of Everyday Noise Sounds using Auditory Augmented Reality | Empirical evidence about which environmental sounds users want altered, retained, or masked. | [10.1145/3678957.3685750](https://doi.org/10.1145/3678957.3685750) |
| C027 | 2024 | Real-Time Gaze-Directed Speech Enhancement for Audio-Visual Hearing-Aids | Earlier real-time version of the gaze-plus-head-pose steering pipeline retained in C001. | - |
| 176 | 2023 | Head movement and its relation to hearing | Direct review of head movement as behavioral input to assistive and augmented listening. | [10.3389/fpsyg.2023.1183303](https://doi.org/10.3389/fpsyg.2023.1183303) |
| 049 | 2022 | An Introduction to the Speech Enhancement for Augmented Reality (Spear) Challenge | Directly links egocentric head motion, spatial metadata, and speech enhancement in AR. | [10.1109/iwaenc53105.2022.9914721](https://doi.org/10.1109/iwaenc53105.2022.9914721) |
| 069 | 2022 | Audio Augmented Reality: A Systematic Review of Technologies, Applications, and Future Research Directions | Systematic map of AAR technologies and applications; useful for terminology and snowballing. | [10.17743/jaes.2022.0048](https://doi.org/10.17743/jaes.2022.0048) |
| 221 | 2021 | Low Latency Time Domain Multichannel Speech and Music Source Separation | Direct evidence on low-latency multichannel separation constraints for hearing and AR. | [10.1109/ieeeconf53345.2021.9723106](https://doi.org/10.1109/ieeeconf53345.2021.9723106) |
| 265 | 2021 | Prediction and controlling of auditory perception in augmented environments. A loudness-based dynamic mixing technique | Directly studies dynamic mixing between real and virtual auditory components. | [10.3390/app112210944](https://doi.org/10.3390/app112210944) |
| C037 | 2021 | Investigating age, hearing loss, and background noise effects on speaker-targeted head and eye movements in three-way conversations | Head movements undershoot the talker by 10 to 15 degrees in three-way conversation; supports orientation-error ranges. | [10.1121/10.0003707](https://doi.org/10.1121/10.0003707) |
| C046 | 2020 | Linear versus deep learning methods for noisy speech separation for EEG-informed attention decoding | Compares linear and DNN separators feeding attention decoding in noisy conditions, i.e. control with real separation front ends. | [10.1088/1741-2552/aba6f8](https://doi.org/10.1088/1741-2552/aba6f8) |
| C047 | 2020 | Superhuman Hearing-Virtual Prototyping of Artificial Hearing: a Case Study on Interactions and Acoustic Beamforming | Head-, gaze- and hand-guided virtual beamformers compared in immersive VR. | [10.1109/tvcg.2020.2973059](https://doi.org/10.1109/tvcg.2020.2973059) |
| 295 | 2019 | Six types of audio that DEFY reality!: A taxonomy of audio augmented reality with examples | Taxonomy clarifying competing meanings of audio augmented reality. | [10.1145/3356590.3356615](https://doi.org/10.1145/3356590.3356615) |
| 323 | 2019 | The effect of symmetric and asymmetric directional binaural listening on speech understanding with surrounding cocktail party noise | Perceptual evidence for direction-dependent binaural processing in cocktail-party noise. | [10.1007/s10772-019-09612-x](https://doi.org/10.1007/s10772-019-09612-x) |
| 232 | 2018 | Modeling user intents as context in smartphone-connected hearing AIDS | Frames auditory intent as context for adaptive hearing-device processing. | [10.1145/3213586.3226211](https://doi.org/10.1145/3213586.3226211) |
| 260 | 2018 | Plausible augmentation of auditory scenes using dynamic binaural synthesis for personalized auditory realities | Explicitly adds manipulable virtual audio objects to a measured real acoustic environment. | - |
| C054 | 2018 | BINAURAL MASK-INFORMED SPEECH ENHANCEMENT FOR HEARING AIDS WITH HEAD TRACKING | Head-orientation-aware beam steering with DNN mask estimation for binaural hearing-aid enhancement during head movement. | [10.1109/iwaenc.2018.8521361](https://doi.org/10.1109/iwaenc.2018.8521361) |
| C058 | 2018 | Improving Speech Intelligibility by Hearing Aid Eye-Gaze Steering: Conditions With Head Fixated in a Multitalker Environment | Eye-gaze steering of a hearing aid (EOG vs eye tracker); the EOG condition shows the cost of an imperfect control signal. | [10.1177/2331216518814388](https://doi.org/10.1177/2331216518814388) |
| C056 | 2018 | Evaluating the Performance of a Visually Guided Hearing Aid Using a Dynamic Auditory-Visual Word Congruence Task | Visually guided hearing aid evaluated with unpredictable target changes. | [10.1097/aud.0000000000000532](https://doi.org/10.1097/aud.0000000000000532) |
| C057 | 2018 | GSC-BASED BINAURAL SPEAKER SEPARATION PRESERVING SPATIAL CUES | Binaural speaker separation that preserves spatial cues (GSC-based). | [10.1109/icassp.2018.8462658](https://doi.org/10.1109/icassp.2018.8462658) |
| C064 | 2017 | The Benefit of a Visually Guided Beamformer in a Dynamic Speech Task | Visually guided beamformer in a dynamic task where the target changes location. | [10.1177/2331216517722304](https://doi.org/10.1177/2331216517722304) |
| C062 | 2017 | Enhancing Auditory Selective Attention Using a Visually Guided Hearing Aid | Visually guided hearing aid overview and selective-attention benefit. | [10.1044/2017\_jslhr-h-17-0071](https://doi.org/10.1044/2017\_jslhr-h-17-0071) |
| C061 | 2017 | A ROBUST ADAPTIVE BINAURAL BEAMFORMER FOR HEARING DEVICES | Robust binaural beamforming against look-direction errors caused by head movement. | [10.1109/acssc.2017.8335691](https://doi.org/10.1109/acssc.2017.8335691) |
| C065 | 2016 | BINAURAL SPEAKER LOCALIZATION AND SEPARATION BASED ON A JOINT ITD/ILD MODEL AND HEAD MOVEMENT TRACKING | IMU-controlled binaural localization and GSC separation of simultaneous talkers under head rotation. | [10.1109/icassp.2016.7471711](https://doi.org/10.1109/icassp.2016.7471711) |
| C067 | 2013 | Design and preliminary testing of a visually guided hearing aid | Original design of the visually guided hearing aid (eye tracker steering a beamforming array). | [10.1121/1.4791710](https://doi.org/10.1121/1.4791710) |
| 091 | 2004 | Augmented reality audio for mobile and wearable appliances | Foundational real-plus-virtual auditory-scene architecture for mobile and wearable AAR. | - |
| 188 | 2002 | Hybrid sound reproduction in audio-augmented reality | Early hybrid real/virtual sound reproduction architecture relevant to AAR composition. | - |

## Priority C: reference only

| ID | Year | Study | Use | DOI |
|---:|---:|---|---|---|
| 175 | 2024 | Group Conversations in Noisy Environments (GiN) - Multimedia Recordings for Location-Aware Speech Enhancement | Relevant egocentric conversation dataset with source pose and head-pose metadata. | [10.1109/ojsp.2023.3344379](https://doi.org/10.1109/ojsp.2023.3344379) |
| C023 | 2024 | Effect of room acoustic properties and head orientation on practical speech-in-noise measurements for various spatial configurations | Head orientation changes SRT by up to 8 dB; BRIRs measured on an artificial head. | [10.1051/aacus/2024018](https://doi.org/10.1051/aacus/2024018) |
| C069 | 2013 | Performance of a highly directional microphone array in a multi-talker reverberant environment | Directional array of the visually guided hearing aid in reverberant multi-talker conditions. | [10.1121/1.4800449](https://doi.org/10.1121/1.4800449) |
| C070 | 2009 | Adaptive Beamforming for Moving Array with 3-axis Electronic Compass in Hearing Aids | Early steerable hearing-aid array compensated by a 3-axis compass during head movement. | [10.1109/isce.2009.5156852](https://doi.org/10.1109/isce.2009.5156852) |

## Coverage checks

### Previous review

The new search recovered all 10 priority-A studies from the previous review and 21 of its 25 priority-B studies. The four absent priority-B studies were:

1. *Blind Spatial Impulse Response Generation from Separate Room- and Scene-Specific Information*.
2. *Effect of Environment-Related Cues on Auditory Distance Perception in the Context of Audio-Only Augmented Reality*.
3. *On the Use of Closed-Back Headphones for Active Hear-Through Equalization in Augmented Reality Applications*.
4. *Towards the Design and Evaluation of Delay-Based Modeling of Acoustic Scenes in Mobile Augmented Reality*.

Their absence does not expose a conceptual gap in the present search. They are rendering and acoustic-support studies, not evidence for the source-remixing contribution. They may remain available through backward or forward snowballing if a specific methods paragraph needs them.

### Known-item check for Query 2

Before Query 2 was run, works the project already knew to be close were listed so the query could be judged on whether it returns them.

| Work | Returned by this search |
|---|---|
| Kidd et al. 2013, visually guided hearing aid | Yes (C067) |
| Best et al. 2017, visually guided beamformer in a dynamic task | Yes (C064) |
| Favre-Félix et al. 2018, eye-gaze steering | Yes (C058) |
| Moore et al. 2018, head-tracking-informed enhancement | Yes (C054) |
| Grimm et al. 2018 (indexed as 2020), gaze-based attention model | Yes (C040) |
| Geirnaert et al. 2020, MESD and neuro-steered gain control | Yes (C041) |
| Aroudi and Doclo 2020, cognitive-driven binaural beamforming | Yes (C043) |
| Gaze-Guided Auditory Focus | Yes (C001) |
| Hendrikse, Grimm and Hohmann 2020, head movement and hearing-aid algorithm performance (Trends in Hearing 24) | **No** |
| Geirnaert et al. 2021, IEEE Signal Processing Magazine review of neuro-steered devices | **No** |
| Chen et al. 2024, *Hearable devices with sound bubbles* (Nature Electronics) | **No** |
| Mohapatra et al. 2026, head motion for conversation-partner localization (arXiv 2604.23927) | **No** (preprint, not indexed) |
| Tesch and Gerkmann 2022/2023, steerable spatially selective filters | **No** |
| He et al. 2026, *CoHear* (IMWUT) | **No** (was in the deleted Q2 export) |
| Papavasileiou et al. 2024, real-time binaural reproduction with head tracking (AES 156) | **No** (was in the deleted Q2 export) |

The missing items are added by citation tracking, labelled separately, and are not counted in the database totals.

## Exclusion summary

| Primary reason | Records |
|---|---:|
| AAR application or interaction study without source-object remixing or separator requirements. | 100 |
| Rendering or acoustic-modeling support only; not needed to answer the source-remixing question. | 56 |
| Outside the review's narrowly defined source-remixing and separator-requirements scope. | 36 |
| Clinical, accessibility, or safety application without the required source-remixing pipeline. | 32 |
| Hear-through, equalization, or device-transparency support rather than independent source control. | 30 |
| AAR-adjacent study without direct evidence for source separation, remixing, or intent-controlled enhancement. | 27 |
| Attention-decoding or EEG study without evaluating the resulting gain control or enhancement. | 21 |
| Publication container rather than an individual study. | 17 |
| Generic enhancement or separation without direct AAR object control, listener intent, or scene remixing. | 13 |
| Gaze or eye-movement sensing method without evaluating the steered audio processing. | 6 |
| Outside the scope (unrelated application domain). | 4 |
| Source localization with head-motion compensation; no source-specific gain or enhancement. | 3 |
| Attention-steered beamforming variant; C043 and C046 are retained as representatives of this line. | 3 |
| Generic hearing-aid or binaural processing without listener-steered source control. | 3 |
| EEG-conditioned extraction; control modality and output outside the geometric gain-policy question. | 2 |
| Conference-stage vision is superseded here by the fuller 2020 interactive auditory mediated reality study. | 1 |
| Later book chapter by the same authors substantially overlaps the retained 2024 brain-controlled augmented-hearing article. | 1 |
| Earlier taxonomy extraction is superseded here by the 2024 grounded-theory taxonomy and definition. | 1 |
| Directional-microphone proof of concept without separated source objects, remixing, or separator requirements. | 1 |
| Earlier conference stage superseded by the retained journal article (C043). | 1 |

## Full exclusion log

The detailed log is retained for reproducibility. It is not a reading list.

### AAR application or interaction study without source-object remixing or separator requirements. (100)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 008 | 2022 | 3D Audio + Augmented Reality + AI Chatbots + IoT: An Immersive Conversational Cultural Guide | Scopus |
| 009 | 2022 | 3D Audio + Augmented Reality plus AI Chatbots plus IoT: An Immersive Conversational Cultural Guide | WoS |
| 015 | 2020 | A Cultural Scavenger Hunt Serious Game Based on Audio Augmented Reality | WoS + Scopus |
| 017 | 2025 | A First Evaluation of the Audio Augmented Reality Seamless Navigation Assistant Based on Computer Vision for Blind and Visually Impaired People | WoS + Scopus |
| 020 | 2020 | A new audio augmented reality interaction and adaptation model for museum visits | WoS + Scopus |
| 026 | 2013 | A vision-based location positioning system via augmented reality: An application in humanoid robot navigation | WoS + Scopus |
| 028 | 2018 | ACM International Conference Proceeding Series | Scopus |
| 034 | 2012 | Acoustically aided HMI for ROV navigation | Scopus |
| 040 | 2025 | An Audio Augmented Reality Navigation System for Blind and Visually Impaired People Integrating BIM and Computer Vision | WoS + Scopus |
| 041 | 2018 | An augmented reality audio device helping blind people navigation | WoS + Scopus |
| 043 | 2016 | An Augmented Reality Audio Live Network for Live Electroacoustic Music Concerts | WoS + Scopus |
| 045 | 2026 | An Augmented Reality Audio-Motor Training Game for Improving Speech-in-Noise Perception: Single-Arm Pilot Feasibility Study | WoS + Scopus |
| 047 | 2015 | An experimental study of spatial sound usefulness in searching and navigating through AR environments | WoS + Scopus |
| 053 | 2023 | Are you talking to me? An Audio Augmented Reality conversational guide for cultural heritage | WoS + Scopus |
| 056 | 2020 | Audio AR to support nature connectedness in people with visual disabilities | WoS + Scopus |
| 057 | 2025 | Audio Augmentation in Outdoor Cultural Heritage Sites: A Case Study at the Venetian Walls of Nicosia | WoS + Scopus |
| 058 | 2027 | Audio Augmented Reality for Celestial Objects Through Music-Theoretic and Spatial Sonification | Scopus |
| 059 | 2022 | Audio Augmented Reality for Cultural Heritage Outdoors | WoS |
| 061 | 2019 | Audio Augmented Reality for Interactive Soundwalks, Sound Art and Music Delivery | Scopus |
| 062 | 2018 | Audio augmented reality in public transport for exploring tourist sites | WoS + Scopus |
| 063 | 2023 | Audio Augmented Reality in Smart Learning Environments | WoS + Scopus |
| 064 | 2023 | Audio Augmented Reality Outdoors | WoS + Scopus |
| 065 | 2025 | Audio Augmented Reality Seamless Navigation Assistant Based on GNSS and Computer Vision for Blind and Visually Impaired People | Scopus |
| 066 | 2024 | Audio augmented reality using sonification to enhance visual art experiences: Lessons learned | WoS + Scopus |
| 067 | 2021 | Audio Augmented Reality Using Unity for Marine Tourism | WoS + Scopus |
| 068 | 1995 | Audio Augmented Reality: A Prototype Automated Tour Guide | Scopus |
| 072 | 2019 | Audio legends: Investigating sonic interaction in an augmented reality audio game | WoS + Scopus |
| 075 | 2017 | Audio story and AR platform for youth engagement | WoS + Scopus |
| 077 | 2019 | Audio-augmented museum experiences with gaze tracking | WoS + Scopus |
| 083 | 2022 | Auditory indication system for object-finding in remote collaborative assistance | Scopus |
| 085 | 2019 | Augmented audio-only games: A new generation of immersive acoustic environments through advanced mixing | WoS + Scopus |
| 090 | 2009 | Augmented reality audio for location-based games | Scopus |
| 092 | 2011 | Augmented reality based indoor positioning navigation tool | Scopus |
| 095 | 2026 | Augmented: Life and Death as a Cyborg | Scopus |
| 102 | 2016 | Backend infrastructure supporting audio augmented reality and storytelling | WoS + Scopus |
| 104 | 2024 | Beyond the Smart City. The Urban Digital Twin for the Augmented City: The Vox Hortus Project | WoS + Scopus |
| 110 | 2025 | Birds of a Feather Augment Together: Exploring Sonic Links Between Real and Virtual Worlds in Audio Augmented Reality | WoS + Scopus |
| 115 | 2019 | Bridging audio and augmented reality towards a new generation of serious audio-only games | WoS + Scopus |
| 122 | 2019 | Comparison of two methods of soundscape evaluation | WoS + Scopus |
| 127 | 2018 | Current Use and Future Perspectives of Spatial Audio Technologies in Electronic Travel Aids | WoS |
| 130 | 2022 | Design Dimensions of Co-Located Multi-Device Audio Experiences | WoS + Scopus |
| 132 | 2008 | Designing an assistive device for the blind based on object localization and augmented auditory reality | Scopus |
| 133 | 2019 | Designing an Interactive and Collaborative Experience in Audio Augmented Reality | WoS + Scopus |
| 139 | 2018 | Digitisation of culture: Namibian and international perspectives | Scopus |
| 143 | 2025 | Dynamic Difficulty Adjustment in Audio Augmented Reality Games | WoS + Scopus |
| 149 | 2025 | EgoMusic: An Egocentric Augmented Reality Glasses Dataset for Music | WoS + Scopus |
| 150 | 2009 | Eidola: An interactive augmented reality audio-game prototype | Scopus |
| 152 | 2019 | ENGAGING AUDIO BASED MOBILE APPLICATIONS | WoS |
| 153 | 2023 | Enhancing Art Gallery Visitors' Experiences through Audio Augmented Reality Technology | Scopus |
| 155 | 2024 | Enhancing Tourist Experiences with AI: The Integration of LLMs and Audio Augmented Reality | Scopus |
| 167 | 2025 | Finding My Way: Influence of Different Audio Augmented Reality Navigation Cues on User Experience and Subjective Usefulness | WoS + Scopus |
| 169 | 2010 | Fluid interaction in audio-guided museum visit: Authoring tool and visitor device | Scopus |
| 172 | 2024 | Generative Live Commentaries Interacting with Geospatial Context for Promoting Local Festivals | WoS + Scopus |
| 173 | 2012 | GeoBoids: A mobile AR application for exergaming | Scopus |
| 174 | 2024 | Geofence-to-Conversation: Hierarchical Geofencing for Augmenting City Walks with Large Language Models | WoS + Scopus |
| 183 | 2024 | Hierarchical geofencing for location-aware generative audio tours | Scopus |
| 184 | 2015 | Hierarchical narrowcasting | WoS + Scopus |
| 190 | 2026 | IMMERSIVE TECHNOLOGIES, AFFECT, AND CULTURAL HERITAGE | Scopus |
| 195 | 2025 | Indigenous Cartographies: Pervasive Games and Place-Based Storytelling | WoS + Scopus |
| 198 | 2025 | INTEGRATING BIM-BASED PATH PLANNING WITH AUDIO AUGMENTED REALITY NAVIGATION ASSISTANT FOR BLIND AND VISUALLY IMPAIRED PEOPLE | Scopus |
| 199 | 2021 | Interactive Audio Augmented Reality in Participatory Performance | WoS + Scopus |
| 200 | 2011 | Interactive audio realities: An augmented / mixed reality Audio Game prototype | Scopus |
| 204 | 2026 | Interfacing with history: curating with audio augmented objects | WoS + Scopus |
| 216 | 2026 | LISTENING TO CHANGE: Affect, Atmosphere, Architecture, and Oral Histories in Audio Augmented Reality | Scopus |
| 217 | 2025 | Listening2Painting: Teaching Multimedia Skills Through an Audio Augmented Reality Approach for Arts | Scopus |
| 224 | 2021 | Materialising contexts: virtual soundscapes for real-world exploration | WoS + Scopus |
| 228 | 2012 | Mobile and Ubiquitous Systems: Computing, Networking, and Services - 8th International ICST Conference, MobiQuitous 2011, Revised Selected Papers | Scopus |
| 230 | 2016 | Mobile soundscape mixer – ready for action | WoS + Scopus |
| 238 | 2009 | Multi-user interaction in virtual audio spaces | Scopus |
| 240 | 2023 | Multimodal cooperative learning with a digital pen in inclusive education; [Multimodales kooperatives Lernen mit einem digitalen Stift im inklusiven Unterricht] | Scopus |
| 245 | 2020 | Nature soundscapes: An audio augmented reality experience | WoS + Scopus |
| 246 | 2010 | Navigation performance effects of render method and head-turn latency in mobile audio augmented reality | WoS + Scopus |
| 247 | 2018 | NavigaTone: Seamlessly embedding navigation cues in mobile music listening | WoS + Scopus |
| 248 | 2021 | Neuro-curation: A case study on the use of sonic enhancement of virtual museum exhibits | WoS + Scopus |
| 252 | 2005 | Ontology-based user modeling in an augmented audio reality system for museums | WoS + Scopus |
| 253 | 2012 | Organ Augmented Reality: Audio-Graphical Augmentation of a Classical Instrument | Scopus |
| 261 | 2007 | Pointed ears: Achromatic disposition and musical knowledge as foundation for a history in epistemological sounds; [Gespitzte ohren: Akroamatische dispositive und musisches wissen als grundlage für eine geschichte epistemogener klänge] | Scopus |
| 271 | 2012 | Prototype spatial auditory display for remote planetary exploration | Scopus |
| 284 | 2017 | Rendering visual events as sounds: Spatial attention capture by auditory augmented reality | WoS + Scopus |
| 289 | 2018 | SARIM: A gesture-based sound augmented reality interface for visiting museums | WoS + Scopus |
| 290 | 2012 | Shaking the dead: Multimodal location based experiences for un-stewarded archaeological sites | Scopus |
| 291 | 2007 | Sharp ears - Acroamatic dispositive and artistic knowledge as basis for a historical epistemological sound | WoS |
| 296 | 2018 | Smart tourism in cities: Exploring urban destinations with audio augmented reality | WoS + Scopus |
| 298 | 2025 | Sonomancer: Exploring Sonic Control Schemes for Audio Augmented Reality Games | WoS + Scopus |
| 302 | 2016 | SoundPacman: Audio augmented reality in location-based games | WoS + Scopus |
| 304 | 2021 | SoundsRide: Affordance-Synchronized Music Mixing for In-Car Audio Augmented Reality | Scopus |
| 307 | 2013 | Spatialized audio environmental awareness for blind users with a smartphone | WoS + Scopus |
| 315 | 2019 | The audible artefact: Promoting cultural exploration and engagement with audio augmented reality | WoS + Scopus |
| 317 | 2026 | The Banquet: Participatory Sound Theatre Narratives Driven by Social Ritual Gestures | WoS + Scopus |
| 318 | 2025 | The Case for Audio-First Mixed Reality: An AI-Enhanced Framework | WoS + Scopus |
| 320 | 2023 | The development of an augmented reality audio application for visually impaired persons | WoS + Scopus |
| 321 | 2007 | The development of an ubiquitous learning system based on audio augmented reality | WoS + Scopus |
| 324 | 2025 | The Perception of a Tap: Using Auditory Augmented Reality to Alter the Contact Properties of a Physical Object | WoS + Scopus |
| 329 | 2018 | Towards new modes of collective musical expression through audio augmented reality | Scopus |
| 333 | 2017 | User generated soundscapes activating museum visitors | Scopus |
| 335 | 2009 | Using Audio-Augmented Reality to Assess the Role of Soundscape in Environmental Perception An Experimental Case Study on the UC Berkeley Campus | WoS + Scopus |
| 337 | 2021 | Visual vs auditory augmented reality for indoor guidance | WoS + Scopus |
| 338 | 2019 | Walking in the Head: Methods of Sonic Augmented Reality Navigation | WoS + Scopus |
| 340 | 2012 | What's around me? Spatialized audio augmented reality for blind users with a smartphone | Scopus |
| 341 | 2026 | When Audio Is Enough: Design-Tradeoffs in Multi-Story MR Navigation | WoS + Scopus |

### Rendering or acoustic-modeling support only; not needed to answer the source-remixing question. (56)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 011 | 2015 | A 3D audio augmented reality system for a cultural heritage management and fruition | Scopus |
| 012 | 2022 | A Compact Noise Covariance Matrix Model for MVDR Beamforming | WoS + Scopus |
| 021 | 2006 | A novel sound localization experiment for mobile audio augmented reality applications | WoS + Scopus |
| 030 | 2018 | Acoustic Reflector Localization and Classification | WoS + Scopus |
| 031 | 2016 | Acoustic Selfies for Extraction of External Ear Features in Mobile Audio Augmented Reality | WoS + Scopus |
| 035 | 2020 | Adaptive audio mixing for enhancing immersion in augmented reality audio games | WoS + Scopus |
| 046 | 2024 | An end-to-end approach for blindly rendering a virtual sound source in an audio augmented reality environment | WoS + Scopus |
| 050 | 2014 | Anthropometric-based customization of head-related transfer functions using Isomap in the horizontal plane | WoS + Scopus |
| 054 | 2017 | Assessment of sound source localization of an intra-aural audio wearable device for audio augmented reality applications | WoS + Scopus |
| 093 | 2016 | Augmented Reality Headphone Environment Rendering | WoS + Scopus |
| 099 | 2024 | Automatic Acoustical Material Estimation for Room-Specific Early Reflections in Auditory Augmented Reality (AAR) Application | Scopus |
| 100 | 2005 | Automatic estimation of reverberation time from binaural signals | WoS + Scopus |
| 101 | 2022 | Automatic Parameters Tuning of Late Reverberation Algorithms for Audio Augmented Reality | WoS + Scopus |
| 111 | 2024 | BLIND ESTIMATION OF SPATIAL ROOM IMPULSE RESPONSES USING A PSEUDO REFERENCE SIGNAL<bold> </bold> | WoS + Scopus |
| 112 | 2021 | Blind Room Parameter Estimation Using Multiple Multichannel Speech Recordings | WoS + Scopus |
| 119 | 2023 | Co-Immersion in Audio Augmented Virtuality: The Case Study of a Static and Approximated Late Reverberation Algorithm | WoS + Scopus |
| 120 | 2025 | Comparing Methods for Generating Binaural Room Impulse Responses for Auditory Navigation in Indoor AR | Scopus |
| 121 | 2025 | Comparison of Passive Transparent Headphones for Augmented Reality Audio | Scopus |
| 124 | 2021 | Creation of Auditory Augmented Reality Using a Position-Dynamic Binaural Synthesis System-Technical Components, Psychoacoustic Needs, and Perceptual Evaluation | WoS + Scopus |
| 129 | 2016 | DeepEarNet: individualizing spatial audio with photography, ear shape modeling, and neural networks | WoS + Scopus |
| 141 | 2023 | Discussion of Acoustic and Perceptual Optimization Methods for Measuring Spatial Room Impulse Responses with a Mobile Robotic Platform | Scopus |
| 142 | 2023 | Do-it-yourself headphones and development platform for augmented-reality audio | Scopus |
| 146 | 2026 | Early-time sound field reconstruction from binaural room impulse responses and perceptual evaluation in auditory augmented reality | Scopus |
| 148 | 2026 | Effects of Navigation and Perspective on Presence and Localization in Audio Augmented Reality | Scopus |
| 159 | 2014 | Evaluation of Hear-Through Sound Localization | WoS + Scopus |
| 160 | 2019 | Evaluation of spatial audio quality of the synthesis of binaural room impulse responses for new object positions | Scopus |
| 165 | 2020 | Fast synthesis of perceptually adequate room impulse responses from ultrasonic measurements | WoS + Scopus |
| 171 | 2024 | FROM RIR TO BRIR: A SPARSE RECOVERY BEAMFORMING APPROACH FOR VIRTUAL BINAURAL SOUND RENDERING | WoS + Scopus |
| 206 | 2026 | Interpolation of Sparsely Sampled Array Transfer Functions for Head-Worn Arrays | Scopus |
| 208 | 2024 | Investigating the Influence of Environmental Acoustics and Playback Device for Audio Augmented Reality Applications | Scopus |
| 214 | 2025 | Listener Acoustic Personalization Challenge - LAP24: Head-Related Transfer Function Upsampling | Scopus |
| 223 | 2026 | MATCHING REVERBERANT SPEECH THROUGH LEARNED ACOUSTIC EMBEDDINGS AND FEEDBACK DELAY NETWORKS | Scopus |
| 233 | 2024 | MODIFIED LATE REVERBERATION IN AN AUDIO AUGMENTED REALITY SCENARIO | Scopus |
| 235 | 2023 | MPEG-I Immersive Audio – Reference Model For The Virtual/Augmented Reality Audio Standard | WoS + Scopus |
| 236 | 2026 | MPEG-I Immersive Audio—The ISO/MPEG Standard for Virtual/Augmented Reality Audio | WoS + Scopus |
| 250 | 2023 | On the Effect of User Tracking on Perceived Source Positions in Mobile Audio Augmented Reality | WoS + Scopus |
| 251 | 2019 | On the limitations of sound localization with hearing devices | WoS |
| 255 | 2026 | Perceptual effects of modified late reverberation and reverberation time in auditory augmented reality in two rooms | WoS + Scopus |
| 257 | 2022 | Perceptual Matching of Room Acoustics for Auditory Augmented Reality in Small Rooms - Literature Review and Theoretical Framework | WoS + Scopus |
| 264 | 2022 | Predicting Perceptual Transparency of Head-Worn Devices | WoS + Scopus |
| 266 | 2023 | PRELIMINARY EVALUATION OF THE AURALIZATION OF A REAL INDOOR ENVIRONMENT FOR AUGMENTED REALITY RESEARCH | Scopus |
| 275 | 2018 | Psychophysical validation of binaurally processed sound superimposed upon environmental sound via an unobstructed pinna and an open-ear-canal earspeaker | WoS + Scopus |
| 281 | 2022 | Real-time spatial sound rendering system using LiDAR sensor for auditory augmented reality application | Scopus |
| 283 | 2022 | Real-World Effectiveness of Wearable Augmented Reality Device for Patients with Hearing Loss: Prospective Study | WoS + Scopus |
| 286 | 2023 | Robust reverberation time estimation for audio augmented reality applications | Scopus |
| 287 | 2025 | Room Impulse Response Generation Conditioned on Acoustic Parameters | WoS + Scopus |
| 293 | 2020 | Single-channel blind direct-to-reverberation ratio estimation using masking | WoS + Scopus |
| 305 | 2026 | Spatial Sound Rendering for Audio Augmented Reality | WoS |
| 306 | 2011 | Spatialisation in audio augmented reality using finger snaps | Scopus |
| 309 | 2023 | Subjective Evaluation on the Sense of "Being There" using Augmented reality Room Acoustic Estimator (ARAE) Platform | Scopus |
| 314 | 2024 | Testing Auditory Illusions in Augmented Reality: Plausibility, Transfer-Plausibility, and Authenticity | WoS + Scopus |
| 316 | 2021 | The Availability of a Hidden Real Reference Affects the Plausibility of Position-Dynamic Auditory AR | WoS + Scopus |
| 322 | 2016 | The effect of early impulse response length and visual environment on externalization of binaural virtual sources | Scopus |
| 325 | 2019 | The selfear project: A mobile application for low-cost pinna-related transefr function acquisition | Scopus |
| 330 | 2024 | Towards Perceptual Modeling in Room Acoustics -Connecting Acoustic Parameters with Auditory Perception | Scopus |
| 342 | 2016 | Where are we? Evaluating the current rendering fidelity of mobile audio augmented reality systems | WoS + Scopus |

### Outside the review's narrowly defined source-remixing and separator-requirements scope. (36)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 016 | 2022 | A DIFFERENTIABLE OPTIMISATION FRAMEWORK FOR THE DESIGN OF INDIVIDUALISED DNN-BASED HEARING-AID STRATEGIES | WoS + Scopus |
| 022 | 2022 | A spatial enhancement approach for binaural rendering of head-worn microphone arrays | Scopus |
| 039 | 2025 | Ambient Light Robust Eye-Tracking for Smart Glasses Using Laser Feedback Interferometry Sensors with Elongated Laser Beams | WoS + Scopus |
| 052 | 2020 | Architecture of a Cloud-based Fault-Tolerant Control Platform for improving the QoS of Social Multimedia Applications on SD-WAN | WoS + Scopus |
| 055 | 2015 | Assisted Listening Using a Headset | WoS |
| 081 | 2012 | Auditory display design for exploration in mobile audio-augmented reality | WoS + Scopus |
| 086 | 2022 | Augmented CBRNE Responder - Directions for Future Research | WoS + Scopus |
| 097 | 2022 | Auritus: An Open-Source Optimization Toolkit for Training and Development of Human Movement Models and Filters Using Earables | WoS + Scopus |
| 098 | 2002 | Authoring of virtual sound scenes in the context of the listen project | WoS |
| 118 | 2021 | Clinical Comparison of a Hearing Aid, a Personal Sound Amplification Product, and a Wearable Augmented Reality Device | WoS + Scopus |
| 126 | 2022 | CS-Audio: A 16 pJ/b 0.1-15 Mbps Compressive Sensing IC With DWT Sparsifier for Audio-AR | WoS + Scopus |
| 134 | 2016 | Designing interactions with multilevel auditory displays in mobile audio-augmented reality | WoS + Scopus |
| 145 | 2021 | Earable Computing: A New Area to Think about | WoS + Scopus |
| 163 | 2024 | Factors Influencing Intentions of People with Hearing Impairments to Use Augmented Reality Glasses as Hearing Aids | WoS + Scopus |
| 166 | 2010 | Feature driven rule based framework for automatic modeling of organic shapes in the design of personalized medical prosthetics | Scopus |
| 187 | 2017 | Human-oriented IoT solutions using hearable technology from NEC | Scopus |
| 192 | 2026 | Implementation of Hearing-Loss System Using Multi-Model Neural Networks on AR Glasses | WoS + Scopus |
| 197 | 2025 | Inducing the Presence of Rear Objects through Changes in Auditory Stimuli Using a Virtual Sound-Absorbing Wall | WoS + Scopus |
| 202 | 2009 | Interactive narration within audio augmented realities | WoS + Scopus |
| 203 | 2025 | Interactive Soundscape Mapping for 18th-Century Naples: A Historically Informed Approach | WoS + Scopus |
| 207 | 2025 | Into the Here and Now: Explorations within a New Acoustic Virtual Reality | WoS |
| 222 | 2007 | LScanner: Une interface de type « peephole » pour le contrôle de la spatialisation | Scopus |
| 226 | 2006 | Mixage mobile | Scopus |
| 229 | 2013 | Mobile computing application for industrial field service engineering: A case for ABB service engineers | WoS + Scopus |
| 234 | 2026 | Modulating Auditory Looming Perception via Dynamic Frequency Shifting to Enhance Pedestrian Situation Awareness | WoS + Scopus |
| 237 | 2026 | Multi-user collaboration in augmented reality for beyond-visual-line-of-sight bridge inspection | Scopus |
| 244 | 2004 | My own private kiosk: Privacy-preserving public displays | WoS + Scopus |
| 263 | 2020 | Powered by sweat: Throw out the batteries: Biofuels will change the future of wearable devices | WoS + Scopus |
| 273 | 2007 | Psychoacoustic evaluation of a new earpiece for augmented-reality audio | Scopus |
| 274 | 2009 | Psychoacoustic Evaluation of Systems for Delivering Spatialized Augmented-Reality Audio | WoS + Scopus |
| 294 | 2024 | Situated Conversational Agents for Task Guidance: A Preliminary User Study | WoS + Scopus |
| 297 | 2026 | Solution-processed high-refractive-index coatings for SiC index-matched gratings enabling wide field-of-view augmented-reality displays | WoS + Scopus |
| 310 | 2022 | SYNTHESIS AND EVALUATION OF LO-FI LOW-LOAD HEARING AIDS MODULE WITH PIEZO FILM AND CONDUCTIVE POLYMER | WoS + Scopus |
| 327 | 2013 | Touch-less interaction smartphone on go! | Scopus |
| 328 | 2024 | Towards a Personal Audio Space in Homes: Investigating Future Sound Management with Personal Audio Technologies | WoS + Scopus |
| 334 | 2003 | Using audio to enhance information tasks | Scopus |

### Clinical, accessibility, or safety application without the required source-remixing pipeline. (32)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 013 | 2013 | A comparison of the noise control earphone and the bone conduction headphone in outdoor audio augmented reality for pedestrian and cyclists (An Examination of the Intelligibility of the Annotation Sound in Wind Noise Environment) | Scopus |
| 023 | 2021 | A State-of-Art Review of Digital Technologies for the Next Generation of Tinnitus Therapeutics | WoS |
| 024 | 2017 | A stationary bike in augmented audio reality. An investigation on soundscapes influence on preferred biking speed | Scopus |
| 025 | 2023 | A Survey of Advancements in Real-Time Sign Language Translators: Integration with IoT Technology | WoS |
| 088 | 2022 | Augmented Hearing of Auditory Safety Cues for Construction Workers: A Systematic Literature Review | WoS + Scopus |
| 103 | 2026 | Between Intimacy and Immensity: Composing Multilayered Immersive Live Music for Bone Conduction Headphones and a Speaker-Dome Array | Scopus |
| 116 | 2025 | Bridging the auditory gap: AR smart glasses for real-time speech-to-text and directional audio visualization for the hearing-impaired | WoS |
| 123 | 2023 | Correction to: Augmented Hearing of Auditory Safety Cues for Construction Workers: A Systematic Literature Review (Sensors, (2022), 22, 23, (9135), 10.3390/s22239135) | WoS + Scopus |
| 125 | 2021 | Critical Factors Affecting Intention of Use of Augmented Hearing Protection Technology in Construction | WoS + Scopus |
| 128 | 2026 | Deafness: A Silent Malady | Scopus |
| 131 | 2022 | Design of Audio-Augmented-Reality-Based O&M Orientation Training for Visually Impaired Children | WoS + Scopus |
| 136 | 2019 | Development of an auditory rehabilitation tool for children with cochlear implants through a mobile-based VR and AR serious game | WoS + Scopus |
| 144 | 2004 | Ear health care and promotion of hearing amongst school children of slum areas | Scopus |
| 178 | 2007 | Hear-through and mic-through augmented reality: Using bone conduction to display spatialized audio | Scopus |
| 180 | 2002 | Hearing retardation amongst school age Bhutanese refugees | Scopus |
| 181 | 2023 | Hearing Through Bone Conduction Headsets | WoS + Scopus |
| 182 | 2016 | HearTHERE: Networked sensory prosthetics through auditory augmented reality | WoS + Scopus |
| 212 | 2019 | Less is more: Using spatialized auditory and visual cues for target acquisition in a real-world search task | WoS + Scopus |
| 213 | 2024 | ListenBot: Augmented Reality Based Speech To Sign Language Conversion | Scopus |
| 215 | 2013 | Listening experience during music exposure with different augmented hearing protectors | Scopus |
| 242 | 2015 | Music and musician earplugs: Temporary effects of music exposure while wearing hearing protectors | Scopus |
| 243 | 2015 | Musician earplugs: Appreciation and protection | WoS + Scopus |
| 259 | 2025 | Performance and Limitations of Bone Conduction Headphones for Audio Augmented Reality Experiences: Perceptual Evaluation, Spatial Localization, and Immersion | Scopus |
| 272 | 2024 | Proximal auditory AR rehabilitation: system integration and wellness applications—from hearing support up toward vestibular rehabilitation | WoS + Scopus |
| 277 | 2027 | Real-Time AI-Based Smart Hearing Protection Prototype for Enhancing Safety Signal Audibility in Work Zones | WoS + Scopus |
| 280 | 2026 | Real-Time Multilingual Speech-to-Text AR Captioning Glasses for the Deaf and Hard-of-Hearing | Scopus |
| 299 | 2025 | Sound as a Gateway to the Past: Enhancing Cultural Heritage with Audio Augmented Reality through Bone Conduction in the Memorie Sonore Project | Scopus |
| 308 | 2009 | Speech recognition in noise with active and passive hearing protectors: A comparative study | Scopus |
| 312 | 2024 | Technology Usage for Education: Polytechnic Deaf or Hard-of-Hearing Student | Scopus |
| 319 | 2011 | The challenge of localizing vehicle backup alarms: Effects of passive and electronic hearing protectors, ambient noise level, and backup alarm spectral content | WoS + Scopus |
| 326 | 2021 | Tinnitus, Use and Evaluation of Sound Therapy, Current Evidence and Area of Future Tinnitus Research | Scopus |
| 336 | 2009 | Vehicle backup alarm localization (or not): Effects of passive and electronic hearing protectors, ambient noise level, and backup alarm spectral content | Scopus |

### Hear-through, equalization, or device-transparency support rather than independent source control. (30)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 001 | 2021 | (W)earable microphone array and ultrasonic echo localization for coarse indoor environment mapping | WoS + Scopus |
| 014 | 2021 | A constrained optimal hear-through filter design approach for earphones | Scopus |
| 019 | 2011 | A mobile augmented reality audio system with binaural microphones | Scopus |
| 032 | 2020 | Acoustic Transparency in Hearables - Technical Evaluation | WoS |
| 033 | 2020 | Acoustic transparency in hearables for augmented reality audio: Hear-through techniques review and challenges | Scopus |
| 036 | 2016 | Adaptive Equalization of Acoustic Transparency in an Augmented-Reality Headset | WoS + Scopus |
| 042 | 2008 | An augmented reality audio headset | Scopus |
| 044 | 2008 | An Augmented Reality Audio mixer and equalizer | Scopus |
| 048 | 2018 | An individualised acoustically transparent earpiece for hearing devices | WoS |
| 071 | 1997 | Audio Aura: Light-weight audio augmented reality | Scopus |
| 073 | 2025 | Audio Personas: Augmenting Social Perception via Body-Anchored Audio Cues | WoS + Scopus |
| 074 | 2015 | Audio scope: Smartphones as directional microphones in mobile audio augmented reality systems | WoS + Scopus |
| 076 | 2019 | Audio-augmented museum experiences using wearable visual-inertial odometry | WoS + Scopus |
| 078 | 2014 | AudioTorch: Using a Smartphone as Directional Microphone in Virtual Audio Spaces | WoS + Scopus |
| 079 | 2019 | Auditory augmented reality for cyber physical production systems | WoS + Scopus |
| 106 | 2008 | Binaural bone-conducted sound in virtual environments: Evaluation of a portable, multimodal motion simulator prototype | WoS + Scopus |
| 137 | 2012 | Digital augmented reality audio headset | WoS + Scopus |
| 147 | 2025 | Effects of Acoustic Transparency of Wearable Audio Devices on Audio AR | WoS + Scopus |
| 156 | 2022 | EnvironZen: Immersive Soundscapes via Augmented Footstep Sounds in Urban Areas | Scopus |
| 218 | 2013 | Live sound equalization and attenuation with a headset | Scopus |
| 219 | 2017 | Long-term user adaptation to an audio augmented reality system | Scopus |
| 231 | 2007 | Modeling the attenuation of a loosely-fit insert headphone for Augmented Reality Audio | Scopus |
| 239 | 2018 | Multi-user shared augmented audio spaces using motion capture systems | WoS + Scopus |
| 254 | 2019 | Parametric Hear through Equalization for Augmented Reality Audio | WoS + Scopus |
| 276 | 2021 | Rapid prototyping approach for audio augmented reality user experiences | Scopus |
| 279 | 2015 | Real-time context aware audio augmented reality | WoS + Scopus |
| 301 | 2010 | SoundDelta: A study of audio augmented reality using WiFi-distributed Ambisonic cell rendering | Scopus |
| 303 | 2018 | Soundscape of an archaeological site recreated with audio augmented reality | WoS + Scopus |
| 313 | 2019 | Testing audio performance of hearables | WoS + Scopus |
| 332 | 2009 | Usability issues in listening to natural sounds with an augmented reality audio headset | WoS + Scopus |

### AAR-adjacent study without direct evidence for source separation, remixing, or intent-controlled enhancement. (27)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 010 | 2003 | 3D audio augmented reality: Implementation and experiments | WoS + Scopus |
| 051 | 2015 | Applications of Audio Augmented Reality: Wearware, Everyware, Anyware, and Awareware | Scopus |
| 060 | 2019 | Audio augmented reality for human-object interactions | WoS + Scopus |
| 070 | 2025 | Audio Augmented Reality: Concepts, Technologies and Narratives | Scopus |
| 082 | 2015 | Auditory distance presentation in an urban augmented Reality Environment | WoS + Scopus |
| 087 | 2015 | Augmented Hearing Assistance for Elderly People From Requirements to Implementation | WoS + Scopus |
| 089 | 2010 | Augmented reality audio editing | Scopus |
| 107 | 2003 | Binaural positioning system for wearable augmented reality audio | WoS + Scopus |
| 108 | 2026 | Binaural Speech and Distribution Learning for Predicting Auditory Distance Perception in Audio Augmented Reality | Scopus |
| 138 | 2019 | Digital signal processing for audio applications: Then, now and the future | Scopus |
| 140 | 2015 | Dimensions of Spatial Sound and Interface Styles of Audio Augmented Reality: Whereware, Wearware, and Everyware | Scopus |
| 154 | 2026 | Enhancing Pedestrian Situation Awareness Through Auditory Augmented Reality: Effects of Frequency Shift on Vehicle Looming Perception | WoS + Scopus |
| 157 | 2026 | Envisioning Audio Augmented Reality in Everyday Life | WoS + Scopus |
| 177 | 2004 | Head-tracking and subject positioning using binaural headset microphones and common modulation anchor sources | WoS + Scopus |
| 179 | 2019 | Hearing is believing: Synthesizing spatial audio from everyday objects to users | WoS + Scopus |
| 186 | 2013 | Human Factors Research in Audio Augmented Reality | Scopus |
| 191 | 2020 | Impact of feedback design on cognitive effort, usability, and technology use | WoS + Scopus |
| 196 | 2026 | Inducing Earlier Collision Prediction via Dynamic Frequency Shifting of Vehicle Sounds | WoS + Scopus |
| 209 | 2023 | Investigating the use of Spatialized Audio Augmented Reality to enhance the outdoor running experience | WoS + Scopus |
| 210 | 2018 | Learning preferences and soundscapes for augmented hearing | Scopus |
| 225 | 2022 | Methodology for perceptual evaluation of plausibility with self-translation of the listener | Scopus |
| 256 | 2018 | Perceptual evaluation of an augmented audience service under realistic live conditions | Scopus |
| 258 | 2016 | Perceptual weighting of binaural information: toward an auditory perceptual ``spatial codec{''} for auditory augmented reality | WoS + Scopus |
| 282 | 2011 | Real-time tracking of speech sources using binaural audio and orientation tracking | Scopus |
| 292 | 2014 | Simplifying Orientation Measurement for Mobile Audio Augmented Reality Applications | WoS + Scopus |
| 300 | 2005 | Sound quality of an augmented reality audio headset | Scopus |
| 339 | 2014 | Warfighter auditory situation awareness: Effects of augmented hearing protection/enhancement devices and TCAPS for military ground combat applications | WoS + Scopus |

### Publication container rather than an individual study. (17)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 002 | 2019 | 16th International Conference on Virtual Reality and Augmented Reality, EuroVR 2019 | Scopus |
| 003 | 2021 | 16th International Joint Conference on Computer Vision, Imaging and Computer Graphics Theory and Applications , VISIGRAPP 2021 | Scopus |
| 004 | 2022 | 1st International Conference on eXtended Reality, XR SALENTO 2022 | Scopus |
| 005 | 2018 | 2018 IEEE 4th VR Workshop on Sonic Interactions for Virtual Environments, SIVE 2018 | Scopus |
| 006 | 2024 | 2024 6th International Conference on Audio for Games | Scopus |
| 007 | 2024 | 2024 IEEE 21st International Conference on Smart Communities: Improving Quality of Life using AI, Robotics and IoT, HONET 2024 | Scopus |
| 029 | 2021 | ACM SIGGRAPH 2021 Labs, SIGGRAPH 2021 | Scopus |
| 037 | 2006 | Advances in Artificial Reality and Tele-Existence - 16th International Conference on Artificial Reality and Telexistence, ICAT 2006, Proceedings | Scopus |
| 038 | 2025 | AES International Conference on Headphone Technology 2025 | Scopus |
| 185 | 2023 | HotMobile 2023 - Proceedings of the 24th International Workshop on Mobile Computing Systems and Applications | Scopus |
| 189 | 2015 | ICT4AgeingWell 2015 - Proceedings of the 1st International Conference on Information and Communication Technologies for Ageing Well and e-Health | Scopus |
| 205 | 2018 | International conference on New Interfaces for Musical Expression, NIME 2018 | Scopus |
| 267 | 2022 | Proceedings of the 17th International Audio Mostly Conference: What You Hear is What You See? Perspectives on Modalities in Sound and Music Interaction, AM 2022 | Scopus |
| 268 | 2016 | Proceedings of the ACM Symposium on Virtual Reality Software and Technology, VRST | Scopus |
| 269 | 2016 | Proceedings of the AES International Conference | Scopus |
| 270 | 2011 | Proceedings of the MobileHCI 2011 ACM: Interacting with Sound - A Workshop Exploring Context-Aware, Local and Social Audio Applications, IwS 2011 | Scopus |
| 331 | 2021 | UIST 2021 - Proceedings of the 34th Annual ACM Symposium on User Interface Software and Technology | Scopus |

### Generic enhancement or separation without direct AAR object control, listener intent, or scene remixing. (13)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 018 | 2009 | A FPGA-based adaptive noise cancelling system | Scopus |
| 027 | 2018 | A Wearable Platform for Research in Augmented Hearing | WoS + Scopus |
| 080 | 2012 | Auditory augmented reality: Object sonification for the visually impaired | WoS + Scopus |
| 135 | 2019 | Detailed evaluation of a wind noise reduction method using DNN for 3D audio navigation system audio augmented reality for bicycles | Scopus |
| 151 | 2013 | Electrode selection and other design considerations for a modular, portable single-channel EEG-augmented hearing aid | WoS + Scopus |
| 158 | 2018 | Evaluation of a Wind Noise Reduction Method Using DNN for Bicycle Audio Augmented Reality Systems | WoS + Scopus |
| 164 | 2023 | FASS: Firefighter Audio Safety Systems | WoS |
| 193 | 2025 | Implementation of Hearing-Loss System Using Whisper Neural Networks on AR Glasses | Scopus |
| 194 | 2023 | Improvement of MVDR Beamformer’s Performance Based on Spectral Mask | Scopus |
| 227 | 2023 | Mixed-Delay Distributed Beamforming for Own-Speech Separation in Hearing Devices with Wireless Remote Microphones | WoS + Scopus |
| 241 | 2025 | Multimodal learning-based speech enhancement and separation, recent innovations, new horizons, challenges and real-world applications | Scopus |
| 249 | 2017 | On a wind noise countermeasure for bicycle audio augmented reality systems | WoS + Scopus |
| 285 | 2021 | Ripples: An Auditory Augmented Reality iOS Application for the Atlanta Botanical Garden | Scopus |

### Conference-stage vision is superseded here by the fuller 2020 interactive auditory mediated reality study. (1)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 096 | 2018 | Augmenting human hearing through interactive auditory mediated reality | WoS + Scopus |

### Directional-microphone proof of concept without separated source objects, remixing, or separator requirements. (1)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 288 | 2018 | S5: Selective sensing of single sound sources | Scopus |

### Earlier taxonomy extraction is superseded here by the 2024 grounded-theory taxonomy and definition. (1)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 162 | 2022 | Extracting a Definition and Taxonomy for Audio Augmented Reality (AAR) Using Grounded Theory | Scopus |

### Later book chapter by the same authors substantially overlaps the retained 2024 brain-controlled augmented-hearing article. (1)

| ID | Year | Title | Source |
|---:|---:|---|---|
| 114 | 2026 | Brain-Controlled Selective Hearing in Realistic Multi-Talker Environments | Scopus |

### Attention-decoding or EEG study without evaluating the resulting gain control or enhancement. (21)

| ID | Year | Title | Source |
|---:|---:|---|---|
| C005 | 2026 | Deep learning in auditory attention decoding: A systematic review | Scopus + WoS |
| C006 | 2026 | EEG-based decoding of auditory attention to conversations with turn-taking speakers | Scopus + WoS |
| C009 | 2025 | A Short-time Window ElectroEncephaloGram Auditory Attention Decoding Network Based on Multi-dimensional Characteristics of Temporal-spatial-frequency; [一种基于时空频多维特征的短时窗口脑电听觉注意解码网络] | Scopus |
| C010 | 2025 | A direct comparison of simultaneously recorded scalp, around-ear and in-ear EEG for neural selective auditory attention decoding to speech | Scopus + WoS |
| C011 | 2025 | AADNet: An End-to-End Deep Learning Model for Auditory Attention Decoding | Scopus + WoS |
| C012 | 2025 | AADNet: Exploring EEG Spatiotemporal Information for Fast and Accurate Orientation and Timbre Detection of Auditory Attention Based on a Cue-Masked Paradigm | Scopus + WoS |
| C014 | 2025 | Comparison of Linear and Nonlinear Methods for Decoding Selective Attention to Speech From Ear-EEG Recordings | Scopus + WoS |
| C015 | 2025 | Effects of speaker and listener sex on auditory attention decoding performance | Scopus + WoS |
| C017 | 2025 | Short-window EEG-based auditory attention decoding for neuroadaptive hearing support for smart healthcare | Scopus |
| C018 | 2025 | Unsupervised Accuracy Estimation for Brain-Computer Interfaces Based on Selective Auditory Attention Decoding | Scopus + WoS |
| C021 | 2024 | CSDA: Cross-Session Domain Adaptation in Auditory Attention Decoding of EEG for a Single Subject | Scopus |
| C022 | 2024 | Decoding Envelope and Frequency-Following EEG Responses to Continuous Speech Using Deep Neural Networks | Scopus + WoS |
| C024 | 2024 | Forward Nonlinear Model for Deep Learning of EEG Auditory Attention Detection in Cocktail Party Problem | Scopus |
| C028 | 2024 | Robustness and Generalization Capability Validation of Convolutional Neural Network on a Chinese EEG Auditory Attention Decoding Dataset | Scopus + WoS |
| C031 | 2023 | SUBJECT-SPECIFIC ADAPTATION FOR A CAUSALLY-TRAINED AUDITORY-ATTENTION DECODING SYSTEM | Scopus + WoS |
| C033 | 2021 | Auditory attention decoding from electroencephalography based on long short-term memory networks | Scopus + WoS |
| C036 | 2021 | Inference of the Selective Auditory Attention Using Sequential LMMSE Estimation | Scopus |
| C038 | 2021 | Neural tracking to go: auditory attention decoding and saliency detection with mobile EEG | Scopus + WoS |
| C044 | 2020 | EEG-based Short-time Auditory Attention Detection using Multi-task Deep Learning | Scopus + WoS |
| C050 | 2019 | Congruent audiovisual speech enhances auditory attention decoding with EEG | Scopus + WoS |
| C052 | 2019 | Effects of directional sound processing and listener's motivation on EEG responses to continuous noisy speech: Do normal-hearing and aided hearing-impaired listeners differ? | Scopus + WoS |

### Gaze or eye-movement sensing method without evaluating the steered audio processing. (6)

| ID | Year | Title | Source |
|---:|---:|---|---|
| C035 | 2021 | Eye-gaze Estimation with HEOG and Neck EMG using Deep Neural Networks | Scopus + WoS |
| C048 | 2019 | Absolute Eye Gaze Estimation With Biosensors in Hearing Aids | Scopus + WoS |
| C051 | 2019 | Development of a real-time EOG-based acoustical beamformer algorithm for binaural hearing devices | Scopus |
| C059 | 2018 | Real-time estimation of horizontal gaze angle by saccade integration using in-ear electrooculography | Scopus + WoS |
| C060 | 2018 | Towards mobile gaze-directed beamforming: a novel neuro-technology for hearing loss | Scopus + WoS |
| C063 | 2017 | Real-time estimation of eye gaze by in-ear electrodes | Scopus + WoS |

### Outside the scope (unrelated application domain). (4)

| ID | Year | Title | Source |
|---:|---:|---|---|
| C003 | 2026 | Architectural Asymmetry and Orientation-Averaged Calibration for Joint Acoustic Echo Cancellation and Beamforming in Smart Glasses | Scopus |
| C019 | 2025 | mmET: mmWave Radar-Based Eye Tracking on Smart Glasses | Scopus + WoS |
| C025 | 2024 | Gaze-Adaptive Subtitles for 360° Videos in Virtual Reality | Scopus |
| C029 | 2023 | Driving Behavior Monitoring with Unobtrusive Smart-glasses | Scopus + WoS |

### Source localization with head-motion compensation; no source-specific gain or enhancement. (3)

| ID | Year | Title | Source |
|---:|---:|---|---|
| C020 | 2024 | BINAURAL DIRECTION-OF-ARRIVAL ESTIMATION INCORPORATING HEAD MOVEMENT INFORMATION | Scopus + WoS |
| C066 | 2014 | Improvement in estimation accuracy of a sound source direction by a frequency domain binaural model with information on listener's head movement in a conversation | Scopus |
| C068 | 2013 | Improved estimation of direction of arrival of sound sources for hearing aids using gyroscopic information | Scopus |

### Attention-steered beamforming variant; C043 and C046 are retained as representatives of this line. (3)

| ID | Year | Title | Source |
|---:|---:|---|---|
| C013 | 2025 | Auditory attention decoding based on neural-network for binaural beamforming applications | Scopus + WoS |
| C045 | 2020 | EVALUATION OF JOINT AUDITORY ATTENTION DECODING AND ADAPTIVE BINAURAL BEAMFORMING APPROACH FOR HEARING DEVICES WITH ATTENTION SWITCHING | Scopus + WoS |
| C055 | 2018 | EEG-BASED AUDITORY ATTENTION DECODING USING STEERABLE BINAURAL SUPERDIRECTIVE BEAMFORMER | Scopus + WoS |

### Generic hearing-aid or binaural processing without listener-steered source control. (3)

| ID | Year | Title | Source |
|---:|---:|---|---|
| C034 | 2021 | Binaural Signal Processing in Hearing Aids | Scopus |
| C039 | 2021 | Speech Intelligibility and Spatial Release From Masking Improvements Using Spatial Noise Reduction Algorithms in Bimodal Cochlear Implant Users | Scopus + WoS |
| C042 | 2020 | Auditory Measures for the Next Billion Users | Scopus |

### EEG-conditioned extraction; control modality and output outside the geometric gain-policy question. (2)

| ID | Year | Title | Source |
|---:|---:|---|---|
| C002 | 2026 | Analysis of Brain-Assisted Speech Enhancement Models Incorporating Auditory Attention Decoding | Scopus + WoS |
| C004 | 2026 | BRAINPRINT-MODULATED TARGET SPEAKER EXTRACTION | Scopus |

### Earlier conference stage superseded by the retained journal article (C043). (1)

| ID | Year | Title | Source |
|---:|---:|---|---|
| C049 | 2019 | COGNITIVE-DRIVEN BINAURAL LCMV BEAMFORMER USING EEG-BASED AUDITORY ATTENTION DECODING | Scopus + WoS |

## Interpretation limits

This is a title-and-abstract screen. The 24 priority-A records were then read in full (`FULL_TEXT_REVIEW.md`), and several abstract-level roles above were corrected there (for example, Heintz 2024 and Gaze-Guided Auditory Focus report no audio results). Technical claims should still be checked against the full paper before citation. Passing this screen supports only the statement "not identified in the reviewed set"; it does not prove that no such work exists. Conversely, an excluded rendering or acoustics paper can still be cited later for a narrow implementation fact without being promoted into the conceptual reading set.
