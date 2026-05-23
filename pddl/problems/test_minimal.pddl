(define (problem test-minimal)
  (:domain urban-traffic)
  (:objects
    via-a via-b - via
    auto1 - macchina
  )
  (:init
    (adjacent via-a via-b)
    (= (distance via-a via-b) 30)
    (= (speed-limit via-a via-b) 8.33)
    (at-car auto1 via-a)
    (= (current-speed  auto1)  0)
    (= (acceleration   auto1)  2)
    (= (deceleration   auto1)  4)
    (= (brake-distance auto1) 25)
    (= (moved-distance auto1)  0)
  )
  (:goal (at-car auto1 via-b))
)
