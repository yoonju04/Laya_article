% parity_sim.m  - simulate each model listed in models.txt in Simulink and write <m>_Ysl.csv (17 significant digits).
% usage: matlab -batch "parity_sim('C:\path\to\parity_dir')"   (optional 2nd arg true: set BooleanDataType off at load, diagnostic)
% Writes <m>_Ysl.csv on success, <m>_ERR.txt (full report incl. causes) on failure.
function parity_sim(d, boolOff)
  names = strsplit(strtrim(fileread(fullfile(d,'models.txt'))));
  for i = 1:numel(names)
    m = names{i};
    if isempty(m), continue; end
    try
      U = readmatrix(fullfile(d,[m '_U.csv']));
      assignin('base','uin',U);
      load_system(fullfile(d,[m '.mdl']));
      set_param(m,'UnconnectedInputMsg','none','UnconnectedOutputMsg','none');
      if nargin > 1 && boolOff, set_param(m,'BooleanDataType','off'); end
      so = sim(m,'ReturnWorkspaceOutputs','on');
      y = so.get('yout');
      fid = fopen(fullfile(d,[m '_Ysl.csv']),'w');
      fmt = [repmat('%.17g,',1,size(y,2)-1) '%.17g\n'];
      fprintf(fid, fmt, y.');
      fclose(fid);
      fprintf('%s ok: %d x %d\n', m, size(y,1), size(y,2));
      close_system(m,0);
    catch e
      fprintf('%s FAILED: %s\n', m, e.message);
      fid = fopen(fullfile(d,[m '_ERR.txt']),'w'); fprintf(fid,'%s\n', e.getReport('extended','hyperlinks','off'));
      for c = 1:numel(e.cause), fprintf(fid,'CAUSE %d: %s\n', c, e.cause{c}.getReport('extended','hyperlinks','off')); end
      fclose(fid);
      try, close_system(m,0); catch, end
    end
  end
end
