Pending Kernels
===============

*Added in 7.1.0*

A remote kernel may take a long time to start. With pending kernels enabled,
``await manager.start_kernel()`` returns the kernel ID without waiting for
startup to finish. You can use the ID to retrieve the kernel manager while
startup continues in an asyncio task.

How they work
-------------

Set ``use_pending_kernels=True`` on ``AsyncMultiKernelManager``. This option is
off by default and is not available on the synchronous ``MultiKernelManager``.

The kernel manager's ``ready`` future tracks startup. Awaiting it returns
``None`` on success or raises the startup exception. This is distinct from
waiting for the kernel to respond to messages on the client's channels.

Using pending kernels
---------------------

This script starts two Python kernels (requires ``ipykernel``). It requests
both kernels before waiting for either process to start:

.. code-block:: python

    import asyncio

    from jupyter_client import AsyncMultiKernelManager


    async def main():
        manager = AsyncMultiKernelManager(use_pending_kernels=True)
        try:
            first = await manager.start_kernel(kernel_name="python3")
            second = await manager.start_kernel(kernel_name="python3")
            for kernel_id in (first, second):
                kernel = manager.get_kernel(kernel_id)
                await kernel.ready
                print(f"Started kernel process {kernel_id}")
        finally:
            await manager.shutdown_all(now=True)


    asyncio.run(main())

While the kernel is starting:

* ``restart_kernel(kernel_id)`` and ``interrupt_kernel(kernel_id)`` raise
  ``RuntimeError``.
* ``await manager.shutdown_kernel(kernel_id)`` waits for startup to finish
  before scheduling shutdown. It does not wait for shutdown to finish.
* ``await manager.shutdown_all()`` waits for all managed kernels to shut down.
