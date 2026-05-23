(define (problem test-semaforo-verde)
  (:domain urban-traffic)
  (:objects
    s1 - semaforo
    via-a via-b - via
    auto1 - macchina
  )
  (:init
    (adjacent via-a s1)
    (adjacent s1 via-b)
    (= (distance via-a s1) 40)
    (= (distance s1 via-b) 30)
    ; semaforo parte gia verde - nessuna attesa obbligatoria
    (verde s1)
    (= (phase-timer s1)  0)
    (= (rosso-dur   s1) 10)
    (= (verde-dur   s1) 60)
    (= (giallo-dur  s1)  5)
    (= (speed-limit via-a s1)  8.33)
    (= (speed-limit s1 via-b)  8.33)
    (at-car auto1 via-a)
    (= (current-speed  auto1)  0)
    (= (acceleration   auto1)  2)
    (= (deceleration   auto1)  4)
    (= (brake-distance auto1) 25)
    (= (moved-distance auto1)  0)
  )
  (:goal (at-car auto1 via-b))
)
