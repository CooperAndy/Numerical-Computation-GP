# Member E report text

## 3.2 Periodic Linear Baseline

The comparison method uses the same ordered nodes and periodic parameter values as the
cubic spline. For an interval from node \(i\) to node \(i+1\), including the closing
interval from the final node to the first, let

\[
h_i=t_{i+1}-t_i,\qquad
\alpha=(t-t_i)/h_i.
\]

The reconstructed point is

\[
\mathbf L(t)=(1-\alpha)\mathbf P_i+\alpha\mathbf P_{i+1},
\]

with indices interpreted cyclically and period one. The first node is supplied once and
the output grid contains \(q\) distinct parameters \(j/q\), so the closing endpoint is
not duplicated. The implementation validates the knots and points, stores the interval
widths, and evaluates sorted query points with a monotone interval scan. It therefore
uses \(O(m)\) preparation time and storage, and \(O(m+q)\) time to generate a complete
sorted output curve. This baseline is continuous and interpolatory but does not enforce
derivative continuity.

## 4. Computational Cost

Let \(m\) be the number of interpolation nodes and \(q\) the number of reconstructed
points. B's implementation allocates a dense \(m\times m\) cyclic coefficient matrix and
solves it by partial-pivoted dense LU factorisation. Under the implemented scalar-loop
counting convention, elimination performs

\[
\frac{4m^3-3m^2-m}{6}
\]

arithmetic operations and \(m(m-1)/2\) pivot comparisons. Forward and backward
substitution for the two coordinate right-hand sides use \(4m^2-2m\) arithmetic
operations. The dense solve is therefore \(O(m^3)\) in time and \(O(m^2)\) in storage.
Once fitted, sorted spline evaluation is \(O(m+q)\). The periodic linear baseline needs no
linear solve, so fitting and sorted evaluation remain \(O(m+q)\), with \(O(m)\) model
storage excluding the output array.

The real-vehicle timing experiment used the 20 official vehicles, node counts
\(m\in\{16,32,64,128,256\}\), \(q=4096\) reconstructed points and D's official
\(R=2048\) metric setting. Each vehicle-method-density setting was repeated three times;
medians were calculated from 60 observations at each method-density combination. The
recorded phases were input reading, normalisation, fitting/solving, curve evaluation,
prediction output, and D's unchanged validation, symmetric-distance and IoU pipeline.
Measurements used CPython 3.13.3 and NumPy 2.3.2 on macOS 14.2.1 arm64 with
`time.perf_counter_ns`; garbage collection was disabled during measurement. Input reads
used the operating system's normal file cache, so absolute times are machine- and
environment-dependent.

For the reconstruction pipeline through saved prediction output, the spline median rose
from 2.30 ms at \(m=16\) to 94.76 ms at \(m=256\), driven by the dense fit, whose median
at \(m=256\) was 92.60 ms. The linear pipeline remained between 1.59 and 1.82 ms across
the five densities; its fit took approximately 0.05 ms. At \(m=256\), the spline producer
pipeline was about 57 times slower than the linear producer pipeline on this machine.
D's geometric evaluation required roughly 299--370 ms per setting and dominated the
full end-to-end time for both methods. Because this common evaluation cost also depends
on the produced geometry, it is reported separately and should not be interpreted as the
interpolation algorithm's fitting cost.

The timing and accuracy results show a density-dependent tradeoff. At \(m=16\), the
spline achieved the lower mean normalized contour distance (0.005237 versus 0.006248).
At \(m=256\), the linear baseline was slightly lower (0.0002935 versus 0.0003107) while
requiring much less reconstruction time. The real contours contain corners, pixel
staircases and annotation uncertainty, so these geometric results do not imply the
smooth-ellipse asymptotic error orders.

**Suggested figure captions**

- Figure E1. Mean normalized contour distance against median reconstruction and full
  evaluation time for the same 20 vehicles, five node counts, \(q=4096\), and
  \(R=2048\). Each timing point summarizes three repetitions per vehicle setting.
- Figure E2. Median phase times for the official real-vehicle experiment. The spline's
  dense fit grows strongly with \(m\), whereas the linear fit remains small; D's common
  metric pipeline dominates full end-to-end time.
