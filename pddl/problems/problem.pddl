(define (problem esempio-citta)
  (:domain urban-traffic)

  (:objects
    s-red s-green          - semaforo
    via-start via-mid via-end - via
    p-cross                - passaggio
    auto1                  - macchina
  )

  (:init
    ; topologia: via-start → s-red → via-mid → p-cross → s-green → via-end
    (adjacent via-start s-red)
    (adjacent s-red     via-mid)
    (adjacent via-mid   p-cross)
    (adjacent p-cross   s-green)
    (adjacent s-green   via-end)

    ; s-red: parte rosso, attesa ~8s poi verde
    (rosso s-red)
    (= (phase-timer s-red)  0)
    (= (rosso-dur   s-red)  8)
    (= (verde-dur   s-red) 25)
    (= (giallo-dur  s-red)  4)

    ; s-green: parte già verde, la macchina passa senza frenare
    (verde s-green)
    (= (phase-timer s-green)  0)
    (= (rosso-dur   s-green) 10)
    (= (verde-dur   s-green) 30)
    (= (giallo-dur  s-green)  4)

    ; distanze (m)
    (= (distance via-start s-red)    80)
    (= (distance s-red     via-mid)  30)
    (= (distance via-mid   p-cross)  55)
    (= (distance p-cross   s-green)  30)
    (= (distance s-green   via-end)  40)

    ; limiti di velocità per segmento (m/s)
    (= (speed-limit via-start s-red)   13.89)
    (= (speed-limit s-red     via-mid)  8.33)
    (= (speed-limit via-mid   p-cross)  8.33)
    (= (speed-limit p-cross   s-green)  8.33)
    (= (speed-limit s-green   via-end) 13.89)

    ; passaggio pedonale: pedone attraversa da t=18 per 10s
    (= (ped-timer    p-cross)  0)
    (= (ped-start    p-cross) 18)
    (= (ped-duration p-cross) 10)

    ; auto1
    (at-car auto1 via-start)
    (= (current-speed  auto1)  0)
    (= (acceleration   auto1)  2)
    (= (deceleration   auto1)  4)
    (= (brake-distance auto1) 25)
    (= (moved-distance auto1)  0)
  )

  (:goal (at-car auto1 via-end))


)
