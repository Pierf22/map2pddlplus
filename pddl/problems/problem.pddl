(define (problem city-route)
  (:domain urban-traffic)

  (:objects
    tl-red tl-green        - traffic-light
    st-start st-mid st-end - street
    ped-cross              - crossing
    car1                   - car
  )

  (:init
    (adjacent st-start tl-red)
    (adjacent tl-red   st-mid)
    (adjacent st-mid   ped-cross)
    (adjacent ped-cross tl-green)
    (adjacent tl-green st-end)

    (= (distance st-start tl-red)    80)
    (= (distance tl-red   st-mid)    30)
    (= (distance st-mid   ped-cross) 55)
    (= (distance ped-cross tl-green) 30)
    (= (distance tl-green st-end)    40)

    (= (speed-limit st-start tl-red)    13.89)
    (= (speed-limit tl-red   st-mid)     8.33)
    (= (speed-limit st-mid   ped-cross)  8.33)
    (= (speed-limit ped-cross tl-green)  8.33)
    (= (speed-limit tl-green st-end)    13.89)

    (light-red tl-red)
    (= (signal-timer tl-red)  0)
    (= (red-dur      tl-red)  8)
    (= (green-dur    tl-red) 25)
    (= (yellow-dur   tl-red)  4)

    (light-green tl-green)
    (= (signal-timer tl-green)  0)
    (= (red-dur      tl-green) 10)
    (= (green-dur    tl-green) 30)
    (= (yellow-dur   tl-green)  4)

    (= (ped-timer ped-cross)  0)
    (= (ped-start ped-cross) 18)
    (= (ped-dur   ped-cross) 30)

    (at car1 st-start)
    (= (speed          car1)  0)
    (= (distance-moved car1)  0)
    (= (segment-dist   car1)  0)
    
    ; ── INITIALIZATION FOR MAXIMIZATION ──
    (= (total-distance car1) 0)
    (= (global-timer) 0)
  )

  ; Goal: reach at least 60 seconds of global time
  (:goal (and (>= (global-timer) 60) (at car1 st-end))

  ; Metric: maximize distance covered
  (:metric maximize (total-distance car1))
)
