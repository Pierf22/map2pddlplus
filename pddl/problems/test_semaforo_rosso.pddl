(define (problem test-red-light)
  (:domain urban-traffic)

  ; Topology: st-a --(40m)--> tl1 --(30m)--> st-b
  ; Traffic light starts red — car must brake and wait for green.
  (:objects
    tl1 - traffic-light
    st-a st-b - street
    car1 - car
  )

  (:init
    (adjacent st-a tl1)
    (adjacent tl1 st-b)
    (= (distance    st-a tl1) 40)
    (= (distance    tl1 st-b) 30)
    (= (speed-limit st-a tl1)  8.33)
    (= (speed-limit tl1 st-b)  8.33)

    ; Traffic light starts red — mandatory wait
    (light-red tl1)
    (= (signal-timer tl1)  0)
    (= (red-dur      tl1)  6)
    (= (green-dur    tl1) 30)
    (= (yellow-dur   tl1)  3)

    (at car1 st-a)
    (= (speed          car1)  0)
    (= (speed-cap      car1)  0)
    (= (accel          car1)  2)
    (= (decel          car1)  4)
    (= (brake-dist     car1) 25)
    (= (distance-moved car1)  0)
    (= (segment-dist   car1)  0)
    (= (brake-from     car1)  0)
  )

  (:goal (at car1 st-b))
)
