% log every block output (first N steps) -> <m>_BLK.csv : name,v0,v1,...
function parity_blocks(d, m, N)
  U = readmatrix(fullfile(d,[m '_U.csv']));
  load_system(fullfile(d,[m '.mdl']));
  set_param(m,'BooleanDataType','off','SignalLogging','on','SignalLoggingName','logsout');
  bl = find_system(m,'SearchDepth',1,'Type','Block'); names = {};
  for k = 1:numel(bl)
    b = bl{k}; if strcmp(b,m), continue; end
    ph = get_param(b,'PortHandles');
    if ~isempty(ph.Outport)
      set_param(ph.Outport(1),'DataLogging','on','DataLoggingNameMode','Custom','DataLoggingName',sprintf('b%d',k));
      names{end+1} = {sprintf('b%d',k), get_param(b,'Name')}; %#ok<AGROW>
    end
  end
  in = Simulink.SimulationInput(m); in = in.setExternalInput(U);
  so = sim(in); L = so.logsout;
  fid = fopen(fullfile(d,[m '_BLK.csv']),'w');
  for k = 1:numel(names)
    e = L.getElement(names{k}{1}); v = squeeze(e.Values.Data); v = double(v(1:min(N,numel(v))));
    fprintf(fid,'%s', names{k}{2}); fprintf(fid,',%.17g', v); fprintf(fid,'\n');
  end
  fclose(fid); close_system(m,0); fprintf('done %d blocks\n', numel(names));
end
