(define (problem city-route-with-stop)
  (:domain urban-traffic)

  (:objects
    tl-red tl-green        - traffic-light
    st-start st-mid st-stop st-end - street
    ped-cross              - crossing
    car1                   - car
  )

  (:init
    ; --- Topology ---
    (adjacent st-start tl-red)
    (adjacent tl-red   st-mid)
    (adjacent st-mid   st-stop)
    (adjacent st-stop  ped-cross)
    (adjacent ped-cross tl-green)
    (adjacent tl-green st-end)

    ; --- Stop Signs ---
    (has-stop st-stop)

    ; --- Distances (m) ---
    (= (distance st-start tl-red)    80)
    (= (distance tl-red   st-mid)    30)
    (= (distance st-mid   st-stop)   25)
    (= (distance st-stop  ped-cross) 30)
    (= (distance ped-cross tl-green) 30)
    (= (distance tl-green st-end)    40)

    ; --- Speed Limits (m/s) ---
    (= (speed-limit st-start tl-red)    13.89)
    (= (speed-limit tl-red   st-mid)     8.33)
    (= (speed-limit st-mid   st-stop)    8.33)
    (= (speed-limit st-stop  ped-cross)  8.33)
    (= (speed-limit ped-cross tl-green)  8.33)
    (= (speed-limit tl-green st-end)    13.89)

    ; --- Traffic Lights ---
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

    ; --- Pedestrian Crossings ---
    (= (ped-timer ped-cross)  0)
    (= (ped-start ped-cross) 18)
    (= (ped-dur   ped-cross) 30)

    ; --- Car Initial State ---
    (at car1 st-start)
    (= (speed          car1)  0)
    (= (distance-moved car1)  0)
    (= (segment-dist   car1)  0)
    
    ; --- Metrics ---
    (= (total-distance car1) 0)
    (= (global-timer) 0)
  )

  (:goal (at car1 st-end))

  (:metric maximize (global-timer))
)
