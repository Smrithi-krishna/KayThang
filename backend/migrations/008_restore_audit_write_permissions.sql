REVOKE ALL ON TABLE public.publication_events FROM service_role;
GRANT SELECT ON TABLE public.publication_events TO service_role;

REVOKE ALL ON TABLE public.publication_restore_reviews FROM service_role;
GRANT SELECT ON TABLE public.publication_restore_reviews TO service_role;
