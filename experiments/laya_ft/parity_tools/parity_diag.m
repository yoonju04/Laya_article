function parity_diag(d, m)
  U = readmatrix(fullfile(d,[m '_U.csv']));
  txt = evalc('load_system(fullfile(d,[m ''.mdl'']))');
  fid = fopen(fullfile(d,[m '_LOADWARN.txt']),'w'); fprintf(fid,'%s',txt); fclose(fid);
  set_param(m,'BooleanDataType','off');
  fprintf('U size %d x %d, max %g %g\n', size(U,1), size(U,2), max(U(:,2)), max(U(:,3)));
  in = Simulink.SimulationInput(m); in = in.setExternalInput(U);
  so = sim(in); y = so.yout;
  fprintf('setExternalInput: yout class %s max speed %g max rpm %g\n', class(y), max(y(:,1)), max(y(:,2)));
  ins = find_system(m,'SearchDepth',1,'BlockType','Inport');
  for k=1:numel(ins), fprintf('inport %s Port=%s Interp=%s\n', ins{k}, get_param(ins{k},'Port'), get_param(ins{k},'Interpolate')); end
  fprintf('ExternalInput=%s LoadExternalInput=%s\n', get_param(m,'ExternalInput'), get_param(m,'LoadExternalInput'));
  close_system(m,0);
end
