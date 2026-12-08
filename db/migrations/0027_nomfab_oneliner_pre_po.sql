-- Nominated Fabric one-liner pages (/mis/nomfab-weave, /mis/nomfab-div, /mis/nomfab-subdiv): data master
-- pd-nomfab-oneliner gets the new last column PO_PRE_PO_NO of V2RETAIL.PULSE.V_MST_PD_NOMFAB_ONELINER
-- (buying-portal pre-PO number of rows with no final 51 PO yet; view: snowflake/pd-nomfab/v_mst_pd_nomfab_oneliner.sql).
-- The pages count distinct PO_PRE_PO_NO and sum PO_QTY of those rows (NO. OF PRE-PO (NO PO YET) / PRE-PO QTY).
--
-- Same entry the masters profile would write (masters.profile): the 07:45 masters_profile job would add it too, this
-- makes it explicit. Existing columns, labels and flags are left alone. No-op if the master does not exist or already
-- has the column, so it is safe on a dev database and after a profile run.
update mst.master
   set columns = columns || jsonb_build_array(jsonb_build_object(
         'name', 'PO_PRE_PO_NO', 'label', 'PRE-PO NO.', 'type', 'text',
         'key', false, 'searchable', true, 'filterable', true, 'hidden', false)),
       updated_at = now()
 where code = 'pd-nomfab-oneliner'
   and not exists (select 1 from jsonb_array_elements(columns) c where upper(c ->> 'name') = 'PO_PRE_PO_NO');
