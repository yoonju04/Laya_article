function parity_conn(d, m, blk)
  load_system(fullfile(d,[m '.mdl']));
  all = find_system(m,'SearchDepth',1,'Type','Block'); nun = 0; un = {};
  for k=1:numel(all)
    if strcmp(all{k},m), continue; end
    ph = get_param(all{k},'PortHandles');
    for p = 1:numel(ph.Inport)
      if get_param(ph.Inport(p),'Line') == -1, nun = nun+1; un{end+1} = sprintf('%s:%d', get_param(all{k},'Name'), p); %#ok<AGROW>
      else
        ln = get_param(ph.Inport(p),'Line'); sb = get_param(ln,'SrcBlockHandle');
        if sb == -1, nun = nun+1; un{end+1} = sprintf('%s:%d(nosrc)', get_param(all{k},'Name'), p); end %#ok<AGROW>
      end
    end
  end
  fprintf('%s: %d unconnected inputs: %s\n', m, nun, strjoin(un, ' '));
  ph = get_param([m '/' blk],'PortHandles');
  for p=1:numel(ph.Inport), ln = get_param(ph.Inport(p),'Line'); fprintf('%s in%d <- %s\n', blk, p, get_param(get_param(ln,'SrcBlockHandle'),'Name')); end
  close_system(m,0);
end
