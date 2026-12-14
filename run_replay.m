function run_replay()
%RUN_REPLAY Recreate the synthetic benchmark using only base MATLAB.
root = fileparts(mfilename('fullpath'));
old_path = path;
restore = onCleanup(@() path(old_path));
addpath(fullfile(root, 'matlab'));
out = fullfile(root, 'build');
if ~isfolder(out), mkdir(out); end
n = 1000;
tick = (0:n-1).';
high = tick >= 450 & tick < 470;
frames = [tick, mod(250 + tick, 256), 12000 - 300*high, 1000 + 3000*high];
flat = [tick mod(250 + tick, 256) repmat([12000 1000], n, 1)];
truth = frames(:,3) .* frames(:,4) / 1e6;
truth_J = sum(truth)/1000;
assert(abs(truth_J - 12.696) < 1e-10);

% Loss at either end must be visible. Neither estimator knows the full signal.
drop = @(start,len) frames(tick < start | tick >= start+len, :);
wrap = frames;
wrap(7,2) = 256;  % Tick 6 should wrap from 255 to 0.
mixed = readmatrix(fullfile(root, 'examples', 'mixed_capture.csv'), 'NumHeaderLines', 1);
assert(size(mixed, 2) == 4);
ramp = (12000 * (1000 + 50*(0:31).')) / 1e6;
flat_hidden = flat(~high,:);
assert(isequal(flat_hidden, drop(450,20)), 'The counterexample needs identical observed frames.');
cases = {
    'clean',          frames,                                 truth
    'idle_20',        drop(100,20),                           truth
    'before_rise_20', drop(430,20),                           truth
    'hidden_20',      drop(450,20),                           truth
    'flat_20',        flat_hidden,                            12*ones(n,1)
    'first_20',       drop(0,20),                             truth
    'last_20',        drop(980,20),                           truth
    'pre_3',          drop(447,3),                            truth
    'pre_4',          drop(446,4),                            truth
    'sparse_20',      frames(mod(tick,50) ~= 25,:),           truth
    'bad_wrap',       wrap,                                   truth
    'reordered',      [flipud(frames);frames([1 7 451 470],:)], truth
    'mixed',          mixed,                                  ramp
    'empty',          zeros(0,4),                             truth
};
fields = {'invalid_rows','duplicates','conflicts','missing','short_filled', ...
    'unresolved','max_gap','observed_J','lower_J','upper_J','short_J','all_J'};
values = zeros(size(cases,1), 3+numel(fields));
snips = cell(0,1);
for k = 1:size(cases,1)
    name = cases{k,1};
    rx = cases{k,2};
    ref = cases{k,3};
    r = replay_energy(rx, numel(ref));
    exact = sum(ref)/1000;
    check_bounds(r, exact);
    values(k,:) = [numel(ref),size(rx,1),exact,cellfun(@(key) r.(key),fields)];
    if strcmp(name, 'hidden_20')
        assert(isnan(r.short_J) && abs(r.all_J - 12) < 1e-10);
        assert(abs(r.lower_J - 11.76) < 1e-10 && abs(r.upper_J - 13.26) < 1e-10);
    elseif strcmp(name, 'mixed')
        assert(isequal([r.invalid_rows r.duplicates r.conflicts r.missing ...
            r.short_filled r.unresolved], [2 2 1 9 5 4]));
    elseif strcmp(name, 'reordered')
        assert(r.duplicates == 4 && isequal(r.power_W, truth));
    end
    if ismember(name, {'hidden_20','before_rise_20','pre_3','mixed'})
        if strcmp(name,'mixed'), span = (1:32).'; else, span = (421:491).'; end
        snips{end+1,1} = table(repmat(string(name),numel(span),1),span-1,ref(span), ...
            r.power_W(span),r.short_W(span),r.all_W(span), ...
            'VariableNames',{'name','tick_ms','truth_W','power_W','short_W','all_W'}); %#ok<AGROW>
    end
end
directed = [table(string(cases(:,1)),'VariableNames',{'name'}), ...
    array2table(values,'VariableNames',[{'n','received','truth_J'},fields])];

% Exhaust all legal start ticks, including head/tail gaps without two anchors.
widths = [1 3 4 20];
sweep = nan(sum(n-widths+1), 8);
i = 0;
for len = widths
    for start = 0:n-len
        r = replay_energy(drop(start,len), n);
        check_bounds(r,truth_J);
        interior = start > 0 && start+len < n;
        assert(r.missing == len && r.max_gap == len);
        assert(isfinite(r.all_J) == interior);
        assert(isfinite(r.short_J) == (interior && len <= 3));
        i = i + 1;
        sweep(i,:) = [len start truth_J r.all_J r.short_J r.observed_J r.lower_J r.upper_J];
    end
end
assert(i == size(sweep,1));
sweep = array2table(sweep,'VariableNames',{'gap_ms','start_ms','truth_J','all_J', ...
    'short_J','observed_J','lower_J','upper_J'});
writetable(directed,fullfile(out,'directed.csv'));
writetable(vertcat(snips{:}),fullfile(out,'traces.csv'));
writetable(sweep,fullfile(out,'sweep.csv'));
fprintf('PASS  %d named replays, %d gap placements. Results in build/\n', height(directed), i);
disp(directed(2:5,{'name','truth_J','all_J','short_J','lower_J','upper_J'}));
end

function check_bounds(r, truth_J)
assert(r.lower_J <= truth_J + 1e-10 && truth_J <= r.upper_J + 1e-10);
assert(r.short_filled + r.unresolved == r.missing);
assert(isnan(r.short_J) == (r.unresolved > 0));
end
