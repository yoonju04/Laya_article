% parity_sim.m  - simulate each model listed in models.txt in Simulink and write <m>_Ysl.csv.
% usage (from the parity dir): parity_sim('C:\path\to\parity_dir')
function parity_sim(d)
  names = strsplit(strtrim(fileread(fullfile(d,'models.txt'))));
  for i = 1:numel(names)
    m = names{i};
    if isempty(m), continue; end
    try
      U = readmatrix(fullfile(d,[m '_U.csv']));
      assignin('base','uin',U);
      load_system(fullfile(d,[m '.mdl']));
      set_param(m,'UnconnectedInputMsg','none','UnconnectedOutputMsg','none');
      so = sim(m,'ReturnWorkspaceOutputs','on');
      y = so.get('yout'); t = so.get('tout');
      writematrix(y, fullfile(d,[m '_Ysl.csv']), 'Precision', 17);
      fprintf('%s ok: %d x %d\n', m, size(y,1), size(y,2));
      close_system(m,0);
    catch e
      fprintf('%s FAILED: %s\n', m, e.message);
      try, close_system(m,0); catch, end
    end
  end
end
