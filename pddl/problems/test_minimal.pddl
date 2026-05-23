(define (problem test-minimal)
  (:domain urban-traffic)

  (:objects
    st-a st-b - street
    car1 - car
  )

  (:init
    (adjacent st-a st-b)
    (= (distance    st-a st-b) 30)
    (= (speed-limit st-a st-b)  8.33)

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
