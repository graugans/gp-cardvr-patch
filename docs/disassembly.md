# Bauhn CWS 100: disassembly

How to open the camera and get to the flash chip and the `TX` test pad.
Written from the photos of one teardown, so the order of the steps is a
suggestion. An earlier teardown:
[ttoopp/cws100](https://github.com/ttoopp/cws100).

**Before you start:** unplug USB, take out the battery and the memory card.
Expect to break a clip or two; we did.

**Tools:** thin plastic pick and plastic spudger, small Phillips screwdriver,
tweezers.

## 1. Back cover

No screws hold the cover, only clips. Push the pick into the gap between the
back cover and the top, next to the shutter button, and keep the gap open with it.
Then work around the edge with the spudger, one clip at a time.

<img src="img/disassembly-1-pry.jpg" width="450" alt="Pick and spudger in the gap next to the shutter button">

The clips are small bridges on the cover that hook into the housing. The one
that broke on ours snapped in the middle, so lever beside a clip rather than
right on top of it:

![Inside of the back cover with one broken and one intact clip](img/disassembly-2-cover-clips.jpg)

There are ten: three along the top, three along the bottom, two on each
short side. The yellow marks show where they sit, so you can work next to
them. No cable is attached to the cover.

![Open camera with clip positions, board screws and plugs](img/disassembly-3-inside.jpg)

## 2. Cables and board screws

1. Unplug the speaker. It is the two-pin plug at the lower left.
2. Unplug the flash LED, next to the slide switch.
3. Open the latch of the `TO KEY` connector and pull out the ribbon cable of
   the key board. In the photo it is already out.
4. Remove the four board screws (red marks).

## 3. Lift the board

Lift the board **slowly**: the camera sensor behind the lens still hangs on a
short flex cable. Its bracket is held by two screws. Remove them and the
sensor comes out together with the board. Keep dust off the sensor and the
back of the lens.

![Lifted board with the camera sensor on its flex cable](img/disassembly-4-sensor.jpg)

## 4. Shield can

The side facing the lens carries the shield can. The `TX` pad and the two
LEDs at the right edge are outside it, so for the serial console you can stop
here.

![Board with the shield can fitted](img/disassembly-5-shield.jpg)

SoC and flash are underneath. The can sits in spring clips and is
fixed with a few dabs of glue. Loosen the glue first, then lift the can
evenly. What is below it: [Main board](hardware.md#main-board). How to back
up the flash: [Recovery](hardware.md#recovery).

## Key board

The shutter and power buttons sit on their own small board in the top of the
housing. It does not have to come out to reach the main board.

<img src="img/disassembly-6-key-board.jpg" width="450" alt="Key board EF205C-KEY-V02">

## Putting it back together

Reverse order. Before closing the cover, check that both plugs and the
ribbon cable are in and that no bits of broken clip are left inside; one had
fallen into our housing.
