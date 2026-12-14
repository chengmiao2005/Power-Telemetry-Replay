function test_matlab()
%TEST_MATLAB Boundary checks for replay_energy, with no toolboxes required.
root = fileparts(fileparts(mfilename('fullpath')));
original = path;
restore = onCleanup(@() path(original));
addpath(fullfile(root, 'matlab'));

% Two gaps with hand-calculated linearly increasing power, 1..10 W.
frames = [0 250 1000 1000; 4 254 5000 1000; 9 3 10000 1000];
baseline = replay_energy(frames, 10);
assert(isequaln(baseline, replay_energy(frames, 10, 3)));
assert(baseline.short_filled == 3 && baseline.unresolved == 4);
assert(isnan(baseline.short_J) && abs(baseline.all_J - 0.055) < 1e-12);
for limit = [0 2 3 4 10]
    r = replay_energy(frames, 10, limit);
    assert(r.short_filled == 3*(limit >= 3) + 4*(limit >= 4));
    assert(isequaln(r.all_W, baseline.all_W));
    assert(r.lower_J == baseline.lower_J && r.upper_J == baseline.upper_J);
    assert(isnan(r.short_J) == (limit < 4));
    if limit >= 4, assert(isequal(r.short_W, (1:10).')); end
end

% Reject invalid rows before merging repeated samples. Two readings with
% equal products but different channel pairs remain a conflict.
dirty = [0 250 12000 1000; 0 250 6000 2000; 0 250 12000 1000; ...
         1 251 0 0; 1 251 NaN 0; 1 251 0 0.5; 1 251 Inf 0];
r = replay_energy(flipud(dirty), 3, 10);
assert(isequal([r.invalid_rows r.duplicates r.conflicts], [3 1 1]));
assert(isequaln(r.short_W, [NaN; 0; NaN]) && isnan(r.all_J));
assert(r.observed_J == 0 && abs(r.upper_J - 0.15) < 1e-12);
for candidate = {-1, 0.5, NaN, Inf, [], [2 3]}
    rejected = false;
    try
        replay_energy(frames, 10, candidate{1});
    catch
        rejected = true;
    end
    assert(rejected, 'Invalid gap limit was accepted.');
end
disp('PASS MATLAB gap policies, bounds, edge gaps and input validation');
end
