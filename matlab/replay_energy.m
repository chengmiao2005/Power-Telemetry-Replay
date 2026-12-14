function r = replay_energy(frames, n, maxGap)
%REPLAY_ENERGY Reconstruct n one-millisecond power intervals from received frames.
%   Rows are [tick_ms, seq8, voltage_mV, current_mA] in arrival order.
%   Tick 0 starts the capture. Supply n separately so missing first and last
%   frames remain visible. Energy is in joules, using rectangular integration.
%   maxGap is the longest interior gap to fill in short_W (default 3 ms).
%   Set it to zero to leave all gaps unresolved. all_W still interpolates.

if nargin < 3, maxGap = 3; end
validateattributes(maxGap, {'numeric'}, ...
    {'real', 'scalar', 'finite', 'integer', 'nonnegative'}, mfilename, 'maxGap');
maxGap = double(maxGap);
validateattributes(frames, {'double'}, {'real', 'size', [NaN 4]}, mfilename, 'frames');
validateattributes(n, {'numeric'}, {'real', 'scalar', 'finite', 'integer', 'positive'}, ...
    mfilename, 'n');
n = double(n);
dt = 0.001;
max_mV = 15000;
max_mA = 5000;
max_W = max_mV * max_mA / 1e6;

% The sequence counter wraps. Only the device tick identifies an interval.
tick = frames(:, 1);
valid = all(isfinite(frames) & frames == fix(frames), 2) ...
    & tick >= 0 & tick < n & frames(:, 2) == mod(250 + tick, 256) ...
    & frames(:, 3) >= 0 & frames(:, 3) <= max_mV ...
    & frames(:, 4) >= 0 & frames(:, 4) <= max_mA;
r.invalid_rows = nnz(~valid);

% Count extra copies first, even at ticks that later prove ambiguous.
% Two different voltage/current pairs can yield the same power.
rows = unique(frames(valid, :), 'rows');
r.duplicates = nnz(valid) - size(rows, 1);
slots = rows(:, 1) + 1;
count = zeros(n, 1);
if ~isempty(slots)
    count = accumarray(slots, 1, [n 1]);
end
r.conflicts = nnz(count > 1);
keep = count(slots) == 1;
p = nan(n, 1);
p(slots(keep)) = rows(keep, 3) .* rows(keep, 4) / 1e6;
r.power_W = p;

% Represent each missing run by [first, stop), with a one-based stop index.
missing = isnan(p);
changes = diff([false; missing; false]);
first = find(changes == 1);
stop = find(changes == -1);
width = stop - first;
r.missing = nnz(missing);
r.max_gap = max([0; width]);
r.short_W = p;
r.all_W = p;
for k = 1:numel(first)
    left = first(k) - 1;
    right = stop(k);
    if left < 1 || right > n
        continue  % Neither policy extrapolates beyond the measured data.
    end
    idx = (first(k):right-1).';
    fraction = (idx - left) / (right - left);
    estimate = p(left) + (p(right) - p(left)) .* fraction;
    r.all_W(idx) = estimate;
    if width(k) <= maxGap
        r.short_W(idx) = estimate;
    end
end
r.unresolved = nnz(isnan(r.short_W));
r.short_filled = r.missing - r.unresolved;

% Bounds use only measured intervals and the assumed 0..75 W input range.
% A partial reconstruction must not masquerade as a complete energy estimate.
r.observed_J = sum(p(~missing)) * dt;
r.lower_J = r.observed_J;
r.upper_J = r.observed_J + r.missing * max_W * dt;
r.short_J = sum(r.short_W) * dt;
r.all_J = sum(r.all_W) * dt;
end
