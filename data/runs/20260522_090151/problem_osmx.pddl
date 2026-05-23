(define (problem attraversa-citta)
  (:domain urban-traffic)

  (:objects
    s1 s2 s3                      - semaforo
    via-roma via-dante via-verdi  - via
    auto1                         - macchina
    p-dante p-verdi               - passaggio
  )

  (:init
    ; --- topologia ---
    (adjacent via-roma  via-dante)
    (adjacent via-dante via-verdi)

    ; --- passaggi collegati ai nodi ---
    (crossing-at p-dante via-dante)
    (crossing-at p-verdi via-verdi)

    ; --- semafori ---
    (semaforo-at s1 via-roma)
    (semaforo-at s2 via-dante)
    (semaforo-at s3 via-verdi)

    (rosso s1) (rosso s2) (rosso s3)
    (= (phase-timer s1) 0)
    (= (phase-timer s2) 0)
    (= (phase-timer s3) 0)

    (= (rosso-dur  s1) 10) (= (verde-dur s1) 30) (= (giallo-dur s1) 5)
    (= (rosso-dur  s2) 20) (= (verde-dur s2) 30) (= (giallo-dur s2) 5)
    (= (rosso-dur  s3) 15) (= (verde-dur s3) 30) (= (giallo-dur s3) 5)

    ; --- auto1 ---
    (at-car auto1 via-roma)
    (= (current-speed  auto1) 0)
    (= (max-speed      auto1) 20)
    (= (acceleration   auto1) 2)
    (= (deceleration   auto1) 4)
    (= (brake-distance auto1) 40)
    (= (moved-distance auto1) 0)

    ; --- distanze ---
    (= (distance via-roma  via-dante) 100)
    (= (distance via-dante via-verdi)  80)

    ; --- passaggi pedonali ---
    (= (ped-timer    p-dante) 0)
    (= (ped-start    p-dante) 15)
    (= (ped-duration p-dante) 8)

    (= (ped-timer    p-verdi) 0)
    (= (ped-start    p-verdi) 32)
    (= (ped-duration p-verdi) 6)
  )

  (:goal (at-car auto1 via-verdi))

  (:metric minimize (total-time))

)